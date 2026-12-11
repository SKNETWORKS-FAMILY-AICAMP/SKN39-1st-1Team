"""MySQL 적재 — Phase 1 전처리 → Phase 2 스키마·시드 → Phase 3 데이터 6개 테이블 적재 → Phase 4 뷰 생성·검증.

사용법 (프로젝트 루트에서)
  python -m common.load_mysql --dry-run                    # DB 없이 적재할 행 수·컬럼 길이·시드 일치만 점검
  python -m common.load_mysql                              # .env (또는 환경변수 MYSQL_*) 의 접속 정보 사용
  python -m common.load_mysql --reset                      # 10개 테이블·뷰를 지우고 새로 만든 뒤 적재 (구조 변경 시)
  python -m common.load_mysql --host 127.0.0.1 --port 3306 --user root --database silverdrive --ask-password

접속 정보 우선순위: 명령행 인자 > 환경변수 MYSQL_* > .env
data/ 폴더는 읽기만 하고, 쓰는 곳은 지정한 MySQL 데이터베이스뿐입니다.

다시 실행해도 안전한 이유
  · 01_schema.sql 은 CREATE TABLE IF NOT EXISTS + 시드 ON DUPLICATE KEY UPDATE (DROP 없음)
  · 기준 테이블 4개(시도·위험유형·단계·연결)는 SQL 시드로만 넣고, 적재기는 constants.py 와 같은지 검증만 한다
  · 데이터 테이블 6개는 한 트랜잭션 안에서 비우고 다시 넣는다 → 중간에 실패하면 이전 데이터 그대로
  · IF NOT EXISTS 는 구조가 다른 옛 테이블도 그냥 두므로, 컬럼 구성을 검사해 다르면 --reset 을 안내하고 멈춘다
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
from common import seed_sql  # noqa: E402

TEXT_LIMITS = {  # 01_schema.sql 의 VARCHAR 길이
    "faq_items": {"faq_id": 10, "orig_faq_id": 40, "company": 30, "crawl_type": 10, "category": 40, "tags": 100,
                  "question": 500, "source_url": 500},
    "sigungu_master": {"sigungu_name": 20, "display_name": 30, "geojson_key": 80},
    "risk_types": {"risk_label": 20, "risk_axis": 30, "risk_icon": 8, "color_hex": 7, "risk_summary": 200},
    "faq_stages": {"stage_name": 40, "stage_short": 20, "stage_icon": 8, "stage_desc": 200},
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


def run_sql_file(cur, name: str) -> None:
    for stmt in split_sql((paths.SQL_DIR / name).read_text(encoding="utf-8")):
        cur.execute(stmt)


def check_structure(cur, database: str, tables: dict) -> list[str]:
    """DB 테이블의 컬럼 구성(순서 무관)이 적재할 DataFrame 과 같은지 — IF NOT EXISTS 함정 방지."""
    cur.execute("SELECT TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s",
                (database,))
    have: dict[str, set] = {}
    for t, c in cur.fetchall():
        have.setdefault(str(t), set()).add(str(c))
    issues = []
    for name in etl.TABLE_ORDER:
        want = set(tables[name].columns)
        got = have.get(name, set())
        if got != want:
            issues.append(f"{name}: 없는 컬럼 {sorted(want - got)} · 남는 컬럼 {sorted(got - want)}")
    return issues


def _rows_as_text(df) -> list[tuple]:
    return sorted(tuple("" if _py(v) is None else str(_py(v)) for v in r) for r in df.itertuples(index=False, name=None))


def check_seeds(cur, tables: dict) -> list[str]:
    """DB 기준 테이블 = constants.py (행 추가·삭제·값 변경 모두 감지)."""
    issues = []
    for name in etl.SEED_TABLES:
        df = tables[name]
        cur.execute(f"SELECT {', '.join(f'`{c}`' for c in df.columns)} FROM `{name}`")
        db_rows = sorted(tuple("" if v is None else str(v) for v in r) for r in cur.fetchall())
        if db_rows != _rows_as_text(df):
            issues.append(f"{name}: DB {len(db_rows)}행 ≠ constants.py {len(df)}행 또는 값 불일치")
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description="SilverDrive Korea MySQL 적재")
    ap.add_argument("--host"), ap.add_argument("--port", type=int), ap.add_argument("--user")
    ap.add_argument("--password"), ap.add_argument("--database")
    ap.add_argument("--ask-password", action="store_true", help="비밀번호를 터미널에서 입력")
    ap.add_argument("--no-create-db", action="store_true", help="CREATE DATABASE IF NOT EXISTS 생략")
    ap.add_argument("--dry-run", action="store_true", help="DB 접속 없이 전처리 결과만 점검")
    ap.add_argument("--reset", action="store_true", help="sql/00_reset.sql 로 10개 테이블·뷰를 지우고 새로 만든다")
    args = ap.parse_args()

    t0 = time.perf_counter()
    print("▶ Phase 1  전처리 (data/ 읽기 전용)")
    bundle = etl.build_bundle()
    tables = bundle.tables
    for name in etl.TABLE_ORDER:
        print(f"   {name:<22} {len(tables[name]):>6,}행 × {tables[name].shape[1]}열")
    issues = check_lengths(tables)
    print("   VARCHAR 길이 점검:", "통과" if not issues else issues)
    seed_ok, seed_msg = seed_sql.seed_in_sync()
    print("   01_schema.sql SEED = constants.py:", seed_msg)
    if issues or not seed_ok:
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
        if args.reset:
            print("▶ Phase 2-0  초기화 (sql/00_reset.sql) — 10개 테이블·뷰 삭제")
            run_sql_file(cur, "00_reset.sql")
        print("▶ Phase 2  스키마·시드 (sql/01_schema.sql)")
        run_sql_file(cur, "01_schema.sql")
        conn.commit()
        problems = check_structure(cur, cfg.database, tables)
        if problems:
            print("   ❌ 기존 테이블 구조가 현재 스키마와 다릅니다 (IF NOT EXISTS 는 옛 테이블을 그대로 둡니다):")
            for p_ in problems:
                print("      ·", p_)
            print("   → python -m common.load_mysql --reset 으로 다시 만드세요 (10개 테이블 데이터가 지워집니다).")
            return 3
        print("   ✅ 10개 테이블 컬럼 구성 일치")
        problems = check_seeds(cur, tables)
        if problems:
            for p_ in problems:
                print("   ❌", p_)
            print("   → constants.py 에서 행을 지웠거나 바꿨다면 --reset 으로 다시 만드세요 (시드는 추가·갱신만 합니다).")
            return 3
        print(f"   ✅ 기준 테이블 {len(etl.SEED_TABLES)}개 = constants.py ({', '.join(etl.SEED_TABLES)})")

        print("▶ Phase 3  데이터 적재 (한 트랜잭션: 비우기 → FK 순서로 넣기)")
        for name in reversed(etl.DATA_TABLES):
            cur.execute(f"DELETE FROM `{name}`")
        for name in etl.DATA_TABLES:
            df = tables[name]
            cols = list(df.columns)
            sql = (f"INSERT INTO `{name}` ({', '.join(f'`{c}`' for c in cols)}) "
                   f"VALUES ({', '.join(['%s'] * len(cols))})")
            rows = [tuple(_py(v) for v in r) for r in df.itertuples(index=False, name=None)]
            for i in range(0, len(rows), 500):
                cur.executemany(sql, rows[i:i + 500])
            print(f"   {name:<22} {len(rows):>6,}행")
        conn.commit()
        print("   커밋 완료")

        print("▶ Phase 4  뷰 생성 (sql/02_view.sql) · 검증")
        run_sql_file(cur, "02_view.sql")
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
