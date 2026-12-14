"""MySQL 에 적재된 데이터를 CSV 로 내보내기 (제출용 '수집 데이터' 패키지).

DB 에서 바로 SELECT 한 결과를 테이블마다 CSV 1개로 저장합니다. 앱이 쓰는 뷰(v_district_safety)도 함께 내보냅니다.
내보낸 뒤에는 행 수가 DB 의 COUNT(*) 와 같은지 검사하고, 파일 목록·행 수를 README.md 로 남깁니다.

사용법 (프로젝트 루트에서, .env 의 MYSQL_* 로 접속)
  python -m common.export_db                     # data/DB_내보내기/ 에 저장
  python -m common.export_db --out 다른폴더       # 저장 위치 지정
  python -m common.export_db --zip 산출물.zip      # CSV 폴더를 ZIP 으로도 묶기

CSV 는 엑셀에서 한글이 깨지지 않도록 UTF-8 BOM(utf-8-sig) 으로 저장합니다.
data/원본/, data/정제완료/ 는 건드리지 않습니다.
"""
from __future__ import annotations

import argparse
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import paths, repository  # noqa: E402
from registrations import etl  # noqa: E402

VIEW_NAME = "v_district_safety"
DEFAULT_OUT = paths.DATA_DIR / "DB_내보내기"

DESCRIPTIONS = {
    "sido_master": "시도 17개 기준표 (시드)",
    "sigungu_master": "시군구 229개 기준표 (행정코드·GeoJSON 키)",
    "risk_types": "위험유형 R1~R4 기준표 (시드)",
    "faq_stages": "안전 단계 S1~S5 기준표 (시드)",
    "risk_stage_map": "위험유형 → 추천 단계 연결표 (시드)",
    "district_pop_vehicle": "시군구·연도별 고령인구·차량 등록 (2020~2025)",
    "district_accidents": "시군구·연도별 고령운전자 교통사고·사망·부상",
    "sido_elderly_license": "시도·연도별 65세·75세 이상 운전면허 소지자",
    "sido_owner_age_reg": "시도·연도별 소유자 연령대별 자동차 등록",
    "faq_items": "공공(BS4)·제조사(Selenium) 통합 FAQ",
    VIEW_NAME: "앱 조회용 뷰: 4대 지표 · 전국 평균 · 위험유형 판정",
}


def export(cfg: repository.MySQLConfig, out: Path) -> list[tuple[str, int, int]]:
    """테이블·뷰를 CSV 로 저장. 반환: (이름, CSV 행 수, DB COUNT(*))."""
    out.mkdir(parents=True, exist_ok=True)
    result = []
    conn = repository.connect_mysql(cfg)
    try:
        with conn.cursor() as cur:
            for name in etl.TABLE_ORDER + [VIEW_NAME]:
                cur.execute(f"SELECT * FROM `{name}`")
                df = repository._frame(cur)
                cur.execute(f"SELECT COUNT(*) FROM `{name}`")
                db_count = int(cur.fetchone()[0])
                df.to_csv(out / f"{name}.csv", index=False, encoding="utf-8-sig")
                result.append((name, len(df), db_count))
                print(f"  {name:<22} {len(df):>6}행  (DB {db_count})")
    finally:
        conn.close()
    return result


def write_readme(out: Path, result: list[tuple[str, int, int]], cfg: repository.MySQLConfig) -> None:
    lines = [
        "# DB 내보내기 (MySQL → CSV)",
        "",
        f"- 내보낸 시각: {datetime.now():%Y-%m-%d %H:%M}",
        f"- 원본 DB: MySQL `{cfg.database}` (스키마 `sql/01_schema.sql`, 뷰 `sql/02_view.sql`)",
        "- 생성 명령: `python -m common.export_db`",
        "- 인코딩: UTF-8 BOM (엑셀에서 바로 열림)",
        "",
        "| 파일 | 행 수 | 설명 |",
        "|---|---:|---|",
    ]
    lines += [f"| `{n}.csv` | {rows:,} | {DESCRIPTIONS.get(n, '')} |" for n, rows, _ in result]
    (out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_zip(out: Path, zip_path: Path) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            z.write(f, f"{out.name}/{f.name}")
    print(f"ZIP: {zip_path}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="MySQL → CSV 내보내기")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--zip", type=Path, default=None, help="CSV 폴더를 이 ZIP 파일로도 묶음")
    args = ap.parse_args(argv)

    cfg = repository.load_mysql_config()
    if cfg is None:
        print(".env 에 MYSQL_* 접속 정보가 없습니다 (또는 SILVERDRIVE_FORCE_CSV=1). .env.example 을 참고하세요.")
        return 1
    print(f"MySQL {cfg.user}@{cfg.host}:{cfg.port}/{cfg.database} → {args.out}")
    result = export(cfg, args.out)
    bad = [n for n, rows, cnt in result if rows != cnt]
    write_readme(args.out, result, cfg)
    if bad:
        print(f"행 수 불일치: {bad}")
        return 1
    print(f"완료: {len(result)}개 파일, 모든 행 수가 DB COUNT(*) 와 일치")
    if args.zip:
        make_zip(args.out, args.zip)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
