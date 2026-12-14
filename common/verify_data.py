"""데이터 정합성 검증 (앱 없이 실행) — python -m common.verify_data

명세서 3·6절의 함정(군위군, 전국 행, GeoJSON 250→229, FAQ 마스킹)과
SQL 뷰/쿼리 ↔ pandas 계산 1:1 대조를 한 번에 확인합니다. 하나라도 실패하면 종료 코드 1.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import integrity
from common import repository  # noqa: E402
from common.geo import load_region_geojson  # noqa: E402


def main() -> int:
    t0 = time.perf_counter()
    repo = repository.CsvRepository()
    t = repo.tables
    sido = t["sido_master"].set_index("sido_code")["sido_name"]
    sm = t["sigungu_master"]
    lookup = {(sido[r.sido_code], r.sigungu_name): r.region_code for r in sm.itertuples()}
    geo = load_region_geojson(lookup, dict(zip(sm["region_code"], sm["display_name"])))
    checks = integrity.run_checks(repo.bundle, repo.view(), geo["meta"])
    checks += integrity.sql_parity(t, repo.view(), repository.named_queries())
    group = None
    for c in checks:
        if c["group"] != group:
            group = c["group"]
            print(f"\n[{group}]")
        mark = "✅" if c["ok"] else "❌"
        note = f"  ({c['note']})" if c["note"] else ""
        print(f"  {mark} {c['name']}: 기대 {c['expected']} / 실제 {c['actual']}{note}")
    n_ok = sum(c["ok"] for c in checks)
    print(f"\n결과: {n_ok}/{len(checks)} 통과 · {time.perf_counter() - t0:.1f}초")
    return 0 if n_ok == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
