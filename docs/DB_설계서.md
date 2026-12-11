# SilverDrive Korea — DB 설계서

MySQL 8.0 이상 (로컬 검증 8.4) / InnoDB / `utf8mb4_0900_ai_ci`. DDL은 `sql/01_schema.sql`(테이블 10개 + 기준 데이터 시드), `sql/02_view.sql`(뷰 1개),
앱이 실행하는 쿼리는 `sql/03_app_queries.sql`에 있습니다. 적재는 `python -m common.load_mysql` 한 번으로 끝납니다.
만든 과정과 판단 근거는 [`DB_구축과정.md`](DB_구축과정.md)에 기록했습니다.

## 1. 설계 원칙

1. **공간 단위 2단계** — `sido_master`(17개 시도) ← `sigungu_master`(229개 표준 시군구).
   특별·광역시는 구·군 단위, 도 지역은 시·군 단위(일반시 하위 구는 시로 통합)로 회의에서 확정한 기준을 따릅니다.
2. **통계 ↔ FAQ 연결** — 위험유형 `risk_types`(R1–R4)와 안전 대응 단계 `faq_stages`(S1–S5)를 잇는 브릿지 테이블 `risk_stage_map`.
   양쪽 모두 FK로 묶여 있어 없는 코드가 들어갈 수 없습니다.
3. **허브 뷰** — 4대 지표와 위험유형 판정을 `v_district_safety` 하나에 모아 화면은 이 뷰만 조회합니다.
4. **'전국' 행 제외** — 시도 테이블에는 17개 시도만 넣고, 전국 값은 합계로 계산해 중복 집계를 막습니다.
5. **기준 데이터는 한 곳에서** — 시도·위험유형·단계·연결표 4개는 `common/constants.py`가 원본입니다.
   `01_schema.sql` 맨 아래 SEED 블록은 `python -m common.seed_sql --write`로 생성하고, 둘이 다르면 검증이 실패합니다.
6. **다시 실행해도 안전** — `CREATE TABLE IF NOT EXISTS` + 시드 `ON DUPLICATE KEY UPDATE`, `DROP`은 `--reset`일 때만(`sql/00_reset.sql`).

## 2. ERD

ERD는 두 단계로 나눠 그렸습니다.

- **논리 ERD** — DBMS와 상관없이 *어떤 개체가 있고 서로 어떻게 연결되는지*만 표현합니다. 개체·속성은 한글 업무 용어, 자료형은 쓰지 않습니다.
- **물리 ERD** — MySQL에 실제로 만든 테이블입니다. 영문 테이블·컬럼명, 자료형, PK·FK·UK를 그대로 옮겼습니다(`sql/01_schema.sql`과 1:1).

### 2-1. 논리 ERD

![논리 ERD](images/ERD_논리.png)

원본: [`erd/ERD_논리.mmd`](erd/ERD_논리.mmd) (Mermaid)

읽는 법: 시도 1곳은 시군구를 1개 이상 포함하고(`||--|{`), 시군구 1곳은 연도마다 인구·차량과 사고 기록을 가집니다(`||--o{`).
'위험유형'과 '안전 대응 단계'는 다대다 관계라서, 그 사이를 **위험유형-추천단계** 개체로 풀었습니다.
위험유형 판정(시군구·연도 → 위험유형)은 저장하지 않고 뷰에서 계산하므로 논리 모델에는 관계선이 없습니다(4절).

### 2-2. 물리 ERD

ERDCloud로 그린 발표용 물리 ERD입니다 ([ERDCloud에서 보기](https://www.erdcloud.com/d/gqaojegqfftbze4HQ)).
색상: 파랑 = 기준 테이블 · 초록 = 연도별 통계 · 주황 = 연결 테이블 · 노랑 = FAQ · 보라 = 위험유형 기준표(`risk_types`).

![SilverDrive Korea 물리 ERD (ERDCloud)](images/ERD_ERDCloud.png)

![물리 ERD (Mermaid) — MySQL information_schema 의 실제 자료형·길이·NOT NULL, sql/01_schema.sql 10개 테이블과 1:1](images/ERD_물리.png)

원본: [`erd/ERD_물리.mmd`](erd/ERD_물리.mmd) (Mermaid, MySQL `information_schema`에서 자료형·길이·NOT NULL을 그대로 옮김)

위험유형 **판정**은 뷰(`v_district_safety`)가 하고, 이름·아이콘은 뷰가 `risk_types`에서 `LEFT JOIN`으로 가져옵니다.

## 3. 테이블 명세

| 테이블 | 구분 | 행 수 | PK | 내용 · 출처 |
|---|---|---:|---|---|
| `sido_master` | 차원 (시드) | 17 | sido_code | 17개 광역시도. GeoJSON 코드 앞 2자리(`geo_prefix`) 포함 |
| `sigungu_master` | 차원 | 229 | region_code | 도로교통공단 표준 시군구 코드. 군위군은 `2235`(대구)로 통일 |
| `district_pop_vehicle` | 사실 | 1,374 | (region_code, year) | 65세+ 주민등록인구(KOSIS) · 전체 자동차 등록대수(국토부), 2020–2025 |
| `district_accidents` | 사실 | 1,374 | (region_code, year) | 전체 사고 · 고령운전사고 건수/사망/부상(도로교통공단) |
| `sido_elderly_license` | 사실 | 102 | (sido_code, year) | 시도별 전체·65세+·75세+ 운전면허 소지자(경찰청) |
| `sido_owner_age_reg` | 사실 | 102 | (sido_code, year) | 시도별 60·70·80·90세+ 차주 자동차 등록대수(국토부) |
| `risk_types` | 차원 (시드) | 4 | risk_type_code | 위험유형 R1–R4의 이름·판정 축·아이콘·색·설명 |
| `faq_stages` | 차원 (시드) | 5 | stage_code | 안전 대응 5단계 S1–S5 |
| `risk_stage_map` | 브릿지 (시드) | 8 | (risk_type_code, stage_code) | 위험유형별 1·2순위 추천 단계 |
| `faq_items` | 사실 | 245 | faq_id | 공공(BS4)·제조사(Selenium) FAQ 10개 파일 통합 · 중복 7건 제거 · 연락처 마스킹 |

### 주요 제약조건

- 모든 FK는 `sido_master` / `sigungu_master` / `risk_types` / `faq_stages`를 참조합니다(고아 행 방지). FK는 총 8개입니다.
- (시드) 표시 테이블은 `01_schema.sql`의 SQL 시드로 들어가고, 적재기는 `constants.py`와 값이 같은지만 검사합니다.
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

**위험유형**은 같은 연도 전국 가중평균(1,000명당 사고, 치사율)과 비교해 판정합니다(반올림 전 값으로 비교, 평균과 같으면 '높음' 쪽).
뷰는 판정 코드 `risk_type_code`와 함께 `risk_types`의 `risk_label`·`risk_icon`도 돌려줍니다.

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
| `lagged_change` | ③ 변화·경보 | `LAG() OVER (PARTITION BY region_code ORDER BY year)`로 시작→종료 연도 변화량 |
| `national_by_year` | 홈 · KPI | 연도별 전국 합계 |

## 6. 데이터 보정 내역

- **군위군**: 사고 원본의 경북 코드 `1912` → 대구 `2235`. 2023년은 편입 전후 두 행(17건 + 28건)으로 나뉘어 있어 합산(정제본 45건과 일치).
- **GeoJSON 250 → 229**: 일반구 11개 시의 경계 병합, `세종시`·`인천 남구(→미추홀구)`·`군위군` 보정.
- **FAQ**: 10개 원본 252건 → 중복 7건 제거 → 245건, 전화번호·이메일 `[연락처 마스킹]`, 남은 패턴 0건.

모든 보정은 `python -m common.verify_data`(CSV 모드 38개 항목, MySQL 모드 42개 항목)와 앱의 '데이터·방법론' 화면에서 자동으로 검증됩니다.

## 7. 데이터 흐름 (수집 → 저장 → 조회)

| 단계 | 코드 | 하는 일 |
|---|---|---|
| 수집 (정적 페이지) | `faq/crawl_kotsa.py` | requests + **BeautifulSoup** — TS 한국교통안전공단 FAQ |
| 수집 (동적 페이지) | `faq/crawl_makers.py` | **Selenium** (headless Chrome) — 현대자동차·기아 고객센터 FAQ |
| 수집 (공공 통계) | `data/원본/` | KOSIS 인구, 국토교통부 자동차 등록, 도로교통공단 사고, 경찰청 면허 (파일 내려받기) |
| 정제 | `registrations/etl.py`, `faq/preprocess.py` | 시군구 코드 통일 · 연락처 마스킹 · 10개 테이블 형태로 변환 |
| 저장 | `common/load_mysql.py` | 스키마·시드 → 구조·시드 검사 → 한 트랜잭션으로 적재 → 뷰 → MySQL↔CSV 비교 |
| 조회 | `common/repository.py`, `sql/03_app_queries.sql` | 앱이 PyMySQL로 뷰·이름 붙은 쿼리 실행 (DB가 없으면 같은 로직의 CSV 모드) |
| 내보내기 | `common/export_db.py` | 10개 테이블 + 뷰를 CSV로 저장 (`data/DB_내보내기/`), 행 수 = `COUNT(*)` 검사 |
