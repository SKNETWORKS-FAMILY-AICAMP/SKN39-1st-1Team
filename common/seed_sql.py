"""기준(시드) 테이블 4개의 INSERT 문을 common/constants.py 에서 만들어 sql/01_schema.sql 에 넣는다.

값의 원본은 constants.py 한 곳이다. SQL 파일의 SEED 블록은 사람이 고치지 않고 이 스크립트로만 다시 만든다.
  python -m common.seed_sql            # 01_schema.sql 의 SEED 블록이 constants.py 와 같은지 확인 (다르면 종료 코드 1)
  python -m common.seed_sql --write    # SEED 블록을 constants.py 기준으로 다시 쓴다

같은 검사가 python -m common.verify_data 에도 들어 있어서, 한쪽만 고치면 검증에서 바로 드러난다.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from common import paths  # noqa: E402
from registrations.etl import SEED_TABLES, build_seed_tables  # noqa: E402

BEGIN = "-- >>> SEED BEGIN (python -m common.seed_sql --write 로 생성 · 직접 고치지 말 것)"
END = "-- <<< SEED END"
SCHEMA_FILE = paths.SQL_DIR / "01_schema.sql"

# 다시 실행하면 PK가 같은 행은 PK 외 모든 컬럼을 constants.py 값으로 갱신한다.
PRIMARY_KEYS = {
    "sido_master": ["sido_code"],
    "risk_types": ["risk_type_code"],
    "faq_stages": ["stage_code"],
    "risk_stage_map": ["risk_type_code", "stage_code"],
}


def _lit(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "NULL"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return str(v)
    if hasattr(v, "item"):
        return _lit(v.item())
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def render_seed_sql() -> str:
    tables = build_seed_tables()
    blocks = [BEGIN]
    for name in SEED_TABLES:
        df = tables[name]
        cols = list(df.columns)
        upd = [c for c in cols if c not in PRIMARY_KEYS[name]]
        rows = [f"    ({', '.join(_lit(v) for v in r)})" for r in df.itertuples(index=False, name=None)]
        blocks.append(
            f"INSERT INTO {name} ({', '.join(cols)}) VALUES\n"
            + ",\n".join(rows)
            + "\nAS new\nON DUPLICATE KEY UPDATE "
            + ", ".join(f"{c} = new.{c}" for c in upd)
            + ";"
        )
    blocks.append(END)
    return "\n\n".join(blocks)


def current_block(text: str) -> str | None:
    if BEGIN not in text or END not in text:
        return None
    start = text.index(BEGIN)
    return text[start:text.index(END, start) + len(END)]


def seed_in_sync() -> tuple[bool, str]:
    """(일치 여부, 설명) — verify_data 와 적재기가 쓴다."""
    block = current_block(SCHEMA_FILE.read_text(encoding="utf-8"))
    if block is None:
        return False, "01_schema.sql 에 SEED 블록이 없음"
    if block.strip() != render_seed_sql().strip():
        return False, "01_schema.sql SEED 블록 ≠ constants.py → python -m common.seed_sql --write"
    return True, "일치"


def write_seed() -> bool:
    text = SCHEMA_FILE.read_text(encoding="utf-8")
    block = current_block(text)
    new = render_seed_sql()
    if block is None:
        text = text.rstrip() + "\n\n" + new + "\n"
    elif block.strip() == new.strip():
        return False
    else:
        text = text.replace(block, new)
    SCHEMA_FILE.write_text(text, encoding="utf-8", newline="\n")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="01_schema.sql SEED 블록 생성·확인")
    ap.add_argument("--write", action="store_true", help="constants.py 기준으로 SEED 블록을 다시 쓴다")
    args = ap.parse_args()
    if args.write:
        print("SEED 블록 갱신" if write_seed() else "SEED 블록이 이미 최신입니다")
        return 0
    ok, msg = seed_in_sync()
    print(("✅ " if ok else "❌ ") + msg)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
