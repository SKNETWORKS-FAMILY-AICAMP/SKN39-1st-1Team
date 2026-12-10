# SilverDrive Korea — DB 설계서

MySQL 8.0 / InnoDB / `utf8mb4_0900_ai_ci`. DDL은 `sql/01_schema.sql`(테이블 9개), `sql/02_view.sql`(뷰 1개),
앱이 실행하는 쿼리는 `sql/03_app_queries.sql`에 있습니다. 적재는 `python -m common.load_mysql` 한 번으로 끝납니다.

## 1. 설계 원칙

1. **공간 단위 2단계** — `sido_master`(17개 시도) ← `sigungu_master`(229개 표준 시군구).
   특별·광역시는 구·군 단위, 도 지역은 시·군 단위(일반시 하위 구는 시로 통합)로 회의에서 확정한 기준을 따릅니다.
2. **통계 ↔ FAQ 연결** — 위험유형(R1~R4)과 안전 대응 단계(S1~S5)를 잇는 브릿지 테이블 `risk_stage_map`.
3. **허브 뷰** — 4대 지표와 위험유형 판정을 `v_district_safety` 하나에 모아 화면은 이 뷰만 조회합니다.
4. **'전국' 행 제외** — 시도 테이블에는 17개 시도만 넣고, 전국 값은 합계로 계산해 중복 집계를 막습니다.

## 2. ERD

```mermaid
erDiagram
    sido_master ||--o{ sigungu_master : "sido_code"
    sido_master ||--o{ sido_elderly_license : "sido_code"
    sido_master ||--o{ sido_owner_age_reg : "sido_code"
    sigungu_master ||--o{ district_pop_vehicle : "region_code"
    sigungu_master ||--o{ district_accidents : "region_code"
    faq_stages ||--o{ risk_stage_map : "stage_code"
    faq_stages ||--o{ faq_items : "stage_code"

    sido_master {
        CHAR2 sido_code PK
        VARCHAR sido_name UK
        VARCHAR sido_short
        VARCHAR sido_type
        CHAR2 geo_prefix
        TINYINT sort_order
    }
    sigungu_master {
        CHAR4 region_code PK
        CHAR2 sido_code FK
        VARCHAR sigungu_name
        CHAR1 admin_unit
        VARCHAR display_name
        VARCHAR geojson_key
    }
    district_pop_vehicle {
        CHAR4 region_code PK,FK
        SMALLINT year PK
        INT pop65
        INT total_vehicles
    }
    district_accidents {
        CHAR4 region_code PK,FK
        SMALLINT year PK
        INT all_accidents
        INT elderly_accidents
        INT elderly_deaths
        INT elderly_injuries
    }
    sido_elderly_license {
        CHAR2 sido_code PK,FK
        SMALLINT year PK
        INT total_license
        INT license65
        INT license75
        DECIMAL license65_ratio
    }
    sido_owner_age_reg {
        CHAR2 sido_code PK,FK
        SMALLINT year PK
        INT reg_60s
        INT reg_70s
        INT reg_80s
        INT reg_90plus
    }
    faq_stages {
        CHAR2 stage_code PK
        VARCHAR stage_name
        VARCHAR stage_short
        VARCHAR stage_icon
        VARCHAR stage_desc
        TINYINT sort_order
    }
    risk_stage_map {
        VARCHAR risk_type_code PK
        CHAR2 stage_code PK,FK
        TINYINT recommend_priority
    }
    faq_items {
        VARCHAR faq_id PK
        VARCHAR orig_faq_id
        VARCHAR company
        VARCHAR crawl_type
        CHAR2 stage_code FK
        VARCHAR category
        VARCHAR tags
        VARCHAR question
        TEXT answer_masked
        VARCHAR source_url
        DATETIME collected_at
        TINYINT is_core
        SMALLINT priority_score
    }
```

`risk_stage_map.risk_type_code`는 `v_district_safety.risk_type_code`(뷰에서 계산)와 논리적으로 연결됩니다.

## 3. 테이블 명세

| 테이블 | 구분 | 행 수 | PK | 내용 · 출처 |
|---|---|---:|---|---|
| `sido_master` | 차원 | 17 | sido_code | 17개 광역시도. GeoJSON 코드 앞 2자리(`geo_prefix`) 포함 |
| `sigungu_master` | 차원 | 229 | region_code | 도로교통공단 표준 시군구 코드. 군위군은 `2235`(대구)로 통일 |
| `district_pop_vehicle` | 사실 | 1,374 | (region_code, year) | 65세+ 주민등록인구(KOSIS) · 전체 자동차 등록대수(국토부), 2020–2025 |
| `district_accidents` | 사실 | 1,374 | (region_code, year) | 전체 사고 · 고령운전사고 건수/사망/부상(도로교통공단) |
| `sido_elderly_license` | 사실 | 102 | (sido_code, year) | 시도별 전체·65세+·75세+ 운전면허 소지자(경찰청) |
| `sido_owner_age_reg` | 사실 | 102 | (sido_code, year) | 시도별 60·70·80·90세+ 차주 자동차 등록대수(국토부) |
| `faq_stages` | 차원 | 5 | stage_code | 안전 대응 5단계 S1~S5 |
| `risk_stage_map` | 브릿지 | 8 | (risk_type_code, stage_code) | 위험유형별 1·2순위 추천 단계 |
| `faq_items` | 사실 | 245 | faq_id | 공공(BS4)·제조사(Selenium) FAQ 10개 파일 통합 · 중복 7건 제거 · 연락처 마스킹 |

### 주요 제약조건

- 모든 FK는 `sido_master` / `sigungu_master` / `faq_stages`를 참조합니다(고아 행 방지).
- `risk_stage_map`: `UNIQUE (risk_type_code, recommend_priority)` — 한 위험유형에 같은 순위가 두 번 오지 않음.
- `faq_items`: `FULLTEXT (question, answer_masked) WITH PARSER ngram` — 한국어 부분 검색,
  `KEY (stage_code, is_core, priority_score)` — 맞춤 추천 정렬용.

## 4. 뷰 `v_district_safety` (1,374행)

| 지표 | 계산식 |
|---|---|
| 65세+ 1,000명당 사고 `acc_per_1k_pop65` | 고령운전사고 × 1000 / 65세+ 인구 |
| 차량 1만 대당 사고 `acc_per_10k_cars` | 고령운전사고 × 10000 / 전체 등록차량 |
| 치사율 `fatality_rate` | 사망자 × 100 / 고령운전사고 |
| 고령사고 비중 `elderly_acc_share` | 고령운전사고 × 100 / 전체 사고 |

**위험유형**은 같은 연도 전국 가중평균(1,000명당 사고, 치사율)과 비교해 판정합니다.

| 코드 | 이름 | 조건 | 1순위 → 2순위 추천 단계 |
|---|---|---|---|
| R1_COMPLEX | 복합 고위험 | 빈도 ≥ 평균, 치사율 ≥ 평균 | S1 면허·적성검사 → S5 자진반납·폐차 |
| R2_FATAL | 치명사고 주의 | 빈도 < 평균, 치사율 ≥ 평균 | S2 긴급·경고등 → S1 면허·적성검사 |
| R3_FREQ | 도심 다발형 | 빈도 ≥ 평균, 치사율 < 평균 | S3 ADAS·내비·블랙박스 → S4 정기검사·정비 |
| R4_STABLE | 상대 안정형 | 둘 다 평균 미만 | S4 정기검사·정비 → S1 면허·적성검사 |

0 나누기는 `NULLIF`로 막고, 정밀도 손실을 피하려고 곱셈을 먼저 합니다(`a * 1000.0 / b`).

## 5. 앱 쿼리 (`sql/03_app_queries.sql`)

| 이름 | 쓰는 곳 | 핵심 |
|---|---|---|
| `district_safety` | 전 화면 | 뷰 전체 조회 |
| `recommend_faq` | ① 안전진단 | `ROW_NUMBER() OVER (PARTITION BY 단계 ORDER BY 중요도)`로 1순위 3건 + 2순위 2건 |
| `lagged_change` | ③ 변화·경보 | `LAG() OVER (PARTITION BY region_code ORDER BY year)`로 시작~종료 연도 변화량 |
| `national_by_year` | 홈 · KPI | 연도별 전국 합계 |

## 6. 데이터 보정 내역

- **군위군**: 사고 원본의 경북 코드 `1912` → 대구 `2235`. 2023년은 편입 전후 두 행(17건 + 28건)으로 나뉘어 있어 합산(정제본 45건과 일치).
- **GeoJSON 250 → 229**: 일반구 11개 시의 경계 병합, `세종시`·`인천 남구(→미추홀구)`·`군위군` 보정.
- **FAQ**: 10개 원본 252건 → 중복 7건 제거 → 245건, 전화번호·이메일 `[연락처 마스킹]`, 남은 패턴 0건.

모든 보정은 `python -m common.verify_data`(32개 항목)와 앱의 '데이터·방법론' 화면에서 자동으로 검증됩니다.
