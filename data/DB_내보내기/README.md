# DB 내보내기 (MySQL → CSV)

- 내보낸 시각: 2026-12-11 16:30
- 원본 DB: MySQL `silverdrive` (스키마 `sql/01_schema.sql`, 뷰 `sql/02_view.sql`)
- 생성 명령: `python -m common.export_db`
- 인코딩: UTF-8 BOM (엑셀에서 바로 열림)

| 파일 | 행 수 | 설명 |
|---|---:|---|
| `sido_master.csv` | 17 | 시도 17개 기준표 (시드) |
| `sigungu_master.csv` | 229 | 시군구 229개 기준표 (행정코드·GeoJSON 키) |
| `risk_types.csv` | 4 | 위험유형 R1~R4 기준표 (시드) |
| `faq_stages.csv` | 5 | 안전 단계 S1~S5 기준표 (시드) |
| `risk_stage_map.csv` | 8 | 위험유형 → 추천 단계 연결표 (시드) |
| `district_pop_vehicle.csv` | 1,374 | 시군구·연도별 고령인구·차량 등록 (2020~2025) |
| `district_accidents.csv` | 1,374 | 시군구·연도별 고령운전자 교통사고·사망·부상 |
| `sido_elderly_license.csv` | 102 | 시도·연도별 65세·75세 이상 운전면허 소지자 |
| `sido_owner_age_reg.csv` | 102 | 시도·연도별 소유자 연령대별 자동차 등록 |
| `faq_items.csv` | 245 | 공공(BS4)·제조사(Selenium) 통합 FAQ |
| `v_district_safety.csv` | 1,374 | 앱 조회용 뷰: 4대 지표 · 전국 평균 · 위험유형 판정 |
