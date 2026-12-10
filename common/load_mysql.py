"""MySQL 적재 — Phase 1 전처리 → Phase 2 스키마 → Phase 3 9개 테이블 적재 → Phase 4 뷰 생성·검증.

사용법 (프로젝트 루트에서)
  python -m common.load_mysql --dry-run                    # DB 없이 적재할 행 수·컬럼 길이만 점검
  python -m common.load_mysql                              # .env (또는 환경변수 MYSQL_*) 의 접속 정보 사용
  python -m common.load_mysql --host 127.0.0.1 --port 3306 --user root --database silverdrive --ask-password

접속 정보 우선순위: 명령행 인자 > 환경변수 MYSQL_* > .env
data/ 폴더는 읽기만 하고, 쓰는 곳은 지정한 MySQL 데이터베이스뿐입니다 (기존 9개 테이블·뷰는 다시 만듭니다).
"""
from __future__ import annotations

import argparse
import getpass
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:  # python common/load_mysql.py 로 직접 실행해도 동작
    sys.path.insert(0, str(ROOT))

from registrations import analytics
from registrations import etl
from common import integrity
from common import paths
from common import repository  # noqa: E402

TEXT_LIMITS = {  # 01_schema.sql 의 VARCHAR 길이
    "faq_items": {"faq_id": 10, "orig_faq_id": 40, "company": 30, "crawl_type": 10, "category": 40, "tags": 100,
                  "question": 500, "source_url": 500},
    "sigungu_master": {"sigungu_name": 20, "display_name": 30, "geojson_key": 80},
}


def split_sql(text: str) -> list[str]:
    """줄 끝 ';' 기준으로 문장을 나눈다 (주석 줄은 건너뜀)."""
    stmts, buf = [], []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("--"):
            continue
        buf.append(line)
        if s.endswith(";"):
            stmts.append("\n".join(buf).rstrip().rstrip(";"))
            buf = []
    if any(b.strip() for b in buf):
        stmts.append("\n".join(buf))
    return stmts


def resolve_config(args: argparse.Namespace) -> repository.MySQLConfig | None:
    base = repository.load_mysql_config() or repository.MySQLConfig()
    cfg = repository.MySQLConfig(
        host=args.host or base.host, port=args.port or base.port, user=args.user or base.user,
        password=args.password if args.password is not None else base.password,
        database=args.database or base.database)
    if args.ask_password:
        cfg = repository.MySQLConfig(cfg.host, cfg.port, cfg.user, getpass.getpass(f"{cfg.user}@{cfg.host} 비밀번호: "),
                                     cfg.database)
    return cfg


def _py(v):
    """numpy/pandas 값을 DB 드라이버가 받는 파이썬 기본형으로."""
    if v is None:
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def check_lengths(tables: dict) -> list[str]:
    issues = []
    for t, cols in TEXT_LIMITS.items():
        df = tables[t]
        for c, limit in cols.items():
            n = int(df[c].fillna("").astype(str).str.len().max())
            if n > limit:
                issues.append(f"{t}.{c}: 최대 {n}자 > VARCHAR({limit})")
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="SilverDrive Korea MySQL 적재")
    ap.add_argument("--host"), ap.add_argument("--port", type=int), ap.add_argument("--user")
    ap.add_argument("--password"), ap.add_argument("--database")
    ap.add_argument("--ask-password", action="store_true", help="비밀번호를 터미널에서 입력")
    ap.add_argument("--no-create-db", action="store_true", help="CREATE DATABASE IF NOT EXISTS 생략")
    ap.add_argument("--dry-run", action="store_true", help="DB 접속 없이 전처리 결과만 점검")
    args = ap.parse_args()

    t0 = time.perf_counter()
    print("▶ Phase 1  전처리 (data/ 읽기 전용)")
    bundle = etl.build_bundle()
    tables = bundle.tables
    for name in etl.TABLE_ORDER:
        print(f"   {name:<22} {len(tables[name]):>6,}행 × {tables[name].shape[1]}열")
    issues = check_lengths(tables)
    print("   VARCHAR 길이 점검:", "통과" if not issues else issues)
    if issues:
        return 2
    if args.dry_run:
        print(f"✔ dry-run 완료 ({time.perf_counter() - t0:.1f}초) — DB에는 접속하지 않았습니다.")
        return 0

    cfg = resolve_config(args)
    print(f"▶ 접속 대상: {cfg.label}")
    if not args.no_create_db:
        conn = repository.connect_mysql(cfg, database=False)
        try:
            cur = conn.cursor()
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{cfg.database}` "
                        "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
            conn.commit()
        finally:
            conn.close()

    conn = repository.connect_mysql(cfg)
    try:
        cur = conn.cursor()
        print("▶ Phase 2  스키마 생성 (sql/01_schema.sql)")
        for stmt in split_sql((paths.SQL_DIR / "01_schema.sql").read_text(encoding="utf-8")):
            cur.execute(stmt)
        conn.commit()

        print("▶ Phase 3  적재 (FK 순서)")
        for name in etl.TABLE_ORDER:
            df = tables[name]
            cols = list(df.columns)
            sql = (f"INSERT INTO `{name}` ({', '.join(f'`{c}`' for c in cols)}) "
                   f"VALUES ({', '.join(['%s'] * len(cols))})")
            rows = [tuple(_py(v) for v in r) for r in df.itertuples(index=False, name=None)]
            for i in range(0, len(rows), 500):
                cur.executemany(sql, rows[i:i + 500])
            conn.commit()
            print(f"   {name:<22} {len(rows):>6,}행 적재")

        print("▶ Phase 4  뷰 생성 (sql/02_view.sql) · 검증")
        for stmt in split_sql((paths.SQL_DIR / "02_view.sql").read_text(encoding="utf-8")):
            cur.execute(stmt)
        conn.commit()
        for name in etl.TABLE_ORDER:
            cur.execute(f"SELECT COUNT(*) FROM `{name}`")
            n = cur.fetchone()[0]
            ok = n == len(tables[name])
            print(f"   {'✅' if ok else '❌'} {name:<22} DB {n:,} / 기대 {len(tables[name]):,}")
    finally:
        conn.close()

    # 앱과 같은 경로(MySQLRepository)로 다시 읽어 CSV 계산과 대조
    mrepo = repository.MySQLRepository(cfg)
    csv_view = analytics.build_district_safety(tables)
    checks = integrity.mysql_vs_csv(mrepo.view(), csv_view)
    rec = mrepo.recommend_faq(csv_view.query("display_name == '경북 의성군' and year == 2025")["region_code"].iloc[0], 2025)
    lag = mrepo.lagged_change(2021, 2025)
    checks.append(integrity._c("MySQL", "맞춤 FAQ 추천 (경북 의성군 2025)", "4~6건", f"{len(rec)}건", 4 <= len(rec) <= 6))
    checks.append(integrity._c("MySQL", "LAG 변화량 (2021→2025)", "229개 지역", f"{len(lag)}개", len(lag) == 229))
    for c in checks:
        print(f"   {'✅' if c['ok'] else '❌'} {c['name']}: 기대 {c['expected']} / 실제 {c['actual']}")
    ok = all(c["ok"] for c in checks)
    print(("✔ 완료" if ok else "✖ 확인 필요") + f" ({time.perf_counter() - t0:.1f}초) — 앱을 실행하면 사이드바에 'MySQL 연결됨'이 표시됩니다.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
