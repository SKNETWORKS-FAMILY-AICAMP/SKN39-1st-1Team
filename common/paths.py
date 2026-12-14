"""파일 경로 모음.

`data/` 폴더는 읽기 전용으로만 사용합니다. 앱이 만드는 캐시는 프로젝트 루트의 `.cache/`에만 씁니다.
환경변수 `SILVERDRIVE_DATA_DIR`로 데이터 폴더 위치를 바꿀 수 있습니다.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("SILVERDRIVE_DATA_DIR", REPO_ROOT / "data")).resolve()

CLEAN_DIR = DATA_DIR / "정제완료"
RAW_DIR = DATA_DIR / "원본"
FAQ_DIR = RAW_DIR / "FAQ"

F_SIGUNGU = CLEAN_DIR / "시군구229_고령인구_차량등록_고령사고_통합지표_2020_2025.csv"
F_LICENSE = CLEAN_DIR / "시도17_만65세_75세이상_운전면허소지자_2020_2025.csv"
F_OWNER = CLEAN_DIR / "시도17_60대_90세이상_자동차소유자등록_2020_2025.csv"
F_NATIONAL = CLEAN_DIR / "전국합계_고령인구_차량등록_고령사고_연도별추이_2020_2025.csv"
F_FAQ135 = CLEAN_DIR / "통합FAQ_공공BS4_제조사Selenium_마스킹완료_135건.csv"
F_ACCIDENT = RAW_DIR / "사고" / "도로교통공단_시군구별_대상별_교통사고_2010_2025.csv"
F_GEOJSON = RAW_DIR / "지도" / "대한민국_전국_시군구_행정경계_250개_2018.geojson"

CACHE_DIR = REPO_ROOT / ".cache"
SQL_DIR = REPO_ROOT / "sql"
ASSETS_DIR = REPO_ROOT / "ui" / "assets"
ENV_FILE = REPO_ROOT / ".env"
RAW_CRAWL_DIR = DATA_DIR / "raw" / "faq"   # 크롤러 실행 결과 (원본/정제완료와 분리)
