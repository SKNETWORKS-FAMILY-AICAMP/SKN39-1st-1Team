"""데이터 접근 계층 — MySQL 우선, 연결이 안 되면 CSV로 자동 폴백.

두 구현은 메서드와 반환 컬럼이 같아서 화면 코드는 어느 쪽인지 몰라도 된다.
  view()                       → v_district_safety (1,374행)
  table(name)                  → 10개 테이블 중 하나
  recommend_faq(code, year)    → 위험유형 맞춤 FAQ (ROW_NUMBER)
  lagged_change(start, end)    → 시작~종료 연도 변화량 (LAG)

MySQL 접속 정보 (우선순위)
  1) 환경변수 또는 프로젝트 루트의 .env — MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE
     (.env.example 을 복사해 쓴다. 예전 이름 SILVERDRIVE_MYSQL_* 도 읽는다)
  2) Streamlit Cloud 배포용 st.secrets 의 [mysql] host, port, user, password, database
  SILVERDRIVE_FORCE_CSV=1 이면 MySQL을 시도하지 않는다.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping

import pandas as pd

from registrations import analytics
from registrations import etl
from common import paths


@dataclass(frozen=True)
class MySQLConfig:
    host: str = "127.0.0.1"
    port: int = 3306
    user: str = "root"
    password: str = ""
    database: str = "silverdrive"

    @property
    def label(self) -> str:
        return f"{self.user}@{self.host}:{self.port}/{self.database}"


def load_env_file(path=None) -> None:
    """.env 를 읽어 환경변수에 넣는다 (이미 설정된 값은 덮어쓰지 않음). 파일이 없으면 아무것도 안 한다."""
    path = path or paths.ENV_FILE
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip().removeprefix("export ").strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ.setdefault(key, value)


def _env(name: str, default: str = "") -> str:
    env = os.environ
    return env.get(f"MYSQL_{name}") or env.get(f"SILVERDRIVE_MYSQL_{name}") or default


def load_mysql_config(secrets: Mapping[str, Any] | None = None) -> MySQLConfig | None:
    load_env_file()
    if os.environ.get("SILVERDRIVE_FORCE_CSV") == "1":
        return None
    if _env("HOST") or _env("USER"):
        return MySQLConfig(
            host=_env("HOST", "127.0.0.1"),
            port=int(_env("PORT", "3306")),
            user=_env("USER", "root"),
            password=_env("PASSWORD"),
            database=_env("DATABASE", "silverdrive"),
        )
    if secrets and "mysql" in secrets:
        s = secrets["mysql"]
        return MySQLConfig(host=str(s.get("host", "127.0.0.1")), port=int(s.get("port", 3306)),
                           user=str(s.get("user", "root")), password=str(s.get("password", "")),
                           database=str(s.get("database", "silverdrive")))
    return None


def named_queries() -> dict[str, str]:
    text = (paths.SQL_DIR / "03_app_queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^--\s*name:\s*(\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip().rstrip(";").strip() for i in range(1, len(parts), 2)}


def connect_mysql(cfg: MySQLConfig, database: bool = True):
    """PyMySQL 우선, 없으면 mysql-connector-python. 둘 다 %(name)s 파라미터를 지원한다."""
    try:
        import pymysql
        return pymysql.connect(host=cfg.host, port=cfg.port, user=cfg.user, password=cfg.password,
                               database=cfg.database if database else None, charset="utf8mb4",
                               connect_timeout=3, read_timeout=20, write_timeout=20, autocommit=False)
    except ImportError:
        import mysql.connector  # type: ignore
        kw = dict(host=cfg.host, port=cfg.port, user=cfg.user, password=cfg.password, charset="utf8mb4",
                  connection_timeout=3, autocommit=False)
        if database:
            kw["database"] = cfg.database
        return mysql.connector.connect(**kw)


def _frame(cursor) -> pd.DataFrame:
    cols = [c[0] for c in cursor.description]
    rows = cursor.fetchall()
    df = pd.DataFrame([list(r) for r in rows], columns=cols)
    for c in df.columns:
        if len(df) and isinstance(df[c].dropna().iloc[0] if df[c].notna().any() else None, Decimal):
            df[c] = df[c].astype(float)
    return df


class CsvRepository:
    source = "CSV"

    def __init__(self) -> None:
        self.bundle = etl.build_bundle()
        self.tables = self.bundle.tables
        self._view = analytics.build_district_safety(self.tables)
        self.detail = "data/ 폴더의 정제·원본 CSV를 MySQL 뷰와 같은 조인 로직으로 계산"

    def view(self) -> pd.DataFrame:
        return self._view

    def table(self, name: str) -> pd.DataFrame:
        return self.tables[name]

    def recommend_faq(self, region_code: str, year: int, n1: int = 3, n2: int = 2) -> pd.DataFrame:
        t = self.tables
        return analytics.recommend_faq(self._view, t["risk_stage_map"], t["faq_stages"], t["faq_items"],
                                       region_code, year, {1: n1, 2: n2})

    def lagged_change(self, start: int, end: int) -> pd.DataFrame:
        return analytics.lagged_change(self._view, start, end)


class MySQLRepository:
    source = "MySQL"

    def __init__(self, cfg: MySQLConfig) -> None:
        self.cfg = cfg
        self.queries = named_queries()
        cnt = self._query("view_row_count")
        n = int(cnt.iloc[0]["n"])
        if n == 0:
            raise RuntimeError("v_district_safety 뷰가 비어 있습니다. python -m common.load_mysql 로 먼저 적재하세요.")
        self._view = analytics.normalize_view(self._query("district_safety"))
        self.tables = {name: self._read_table(name) for name in etl.TABLE_ORDER}
        self.detail = f"{cfg.label} · v_district_safety {n:,}행"
        self.bundle = None

    def _run(self, sql: str, params: Mapping[str, Any] | None = None) -> pd.DataFrame:
        conn = connect_mysql(self.cfg)
        try:
            cur = conn.cursor()
            cur.execute(sql, params or None)
            return _frame(cur)
        finally:
            conn.close()

    def _query(self, name: str, **params: Any) -> pd.DataFrame:
        return self._run(self.queries[name], params)

    def _read_table(self, name: str) -> pd.DataFrame:
        if name not in etl.TABLE_ORDER:  # 화이트리스트
            raise ValueError(name)
        df = self._run(f"SELECT * FROM `{name}`")
        for c in ("region_code", "sido_code", "stage_code", "faq_id", "orig_faq_id"):
            if c in df:
                df[c] = df[c].astype(str)
        if "collected_at" in df:
            df["collected_at"] = df["collected_at"].astype(str)
        return df

    def view(self) -> pd.DataFrame:
        return self._view

    def table(self, name: str) -> pd.DataFrame:
        return self.tables[name]

    def recommend_faq(self, region_code: str, year: int, n1: int = 3, n2: int = 2) -> pd.DataFrame:
        df = self._query("recommend_faq", region_code=region_code, year=int(year), n1=int(n1), n2=int(n2))
        return df

    def lagged_change(self, start: int, end: int) -> pd.DataFrame:
        df = self._query("lagged_change", gap=int(end - start), end=int(end))
        df = analytics.normalize_view(df)
        for c in ("prev_acc_per_1k", "prev_fatality", "delta_acc_per_1k", "delta_fatality"):
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
        df["prev_accidents"] = pd.to_numeric(df["prev_accidents"]).astype(int)
        df["prev_risk"] = df["prev_risk"].astype(str)
        return df


def open_repository(secrets: Mapping[str, Any] | None = None) -> tuple[CsvRepository | MySQLRepository, str | None]:
    """(저장소, 폴백 사유) — MySQL 설정이 없거나 실패하면 CSV 저장소를 돌려준다."""
    cfg = load_mysql_config(secrets)
    if cfg is None:
        return CsvRepository(), None
    try:
        return MySQLRepository(cfg), None
    except Exception as exc:  # 드라이버 없음·접속 실패·스키마 없음 모두 폴백
        reason = f"MySQL({cfg.label}) 연결 실패 → CSV 모드로 전환: {type(exc).__name__}: {str(exc)[:160]}"
        return CsvRepository(), reason
