# DB 구축 과정 기록

이 문서는 우리 동네 건강검진(초기 작업명 SilverDrive Korea)의 MySQL DB를 **어떤 순서로, 왜 그렇게 만들었는지** 나중에 다시 떠올릴 수 있게 남긴 작업 일지입니다.
최종 설계 내용(테이블 명세, ERD)은 [`DB_설계서.md`](DB_설계서.md)에 있고, 이 문서는 그 결과에 이르기까지의 **과정과 판단 근거**를 기록합니다.

- 브랜치: `feat/mysql-db` (`feat/streamlit-app`에서 분기, `main`은 건드리지 않음)
- 대상: 로컬 MySQL 8.4 (`127.0.0.1:3306`), DB 이름 `silverdrive`
- 원칙: `data/` 폴더는 읽기만 한다. 비밀번호는 `.env`에만 두고 커밋하지 않는다.

---

## 0. 출발점: 무엇이 이미 있었나

| 구분 | 상태 |
|---|---|
| 스키마 | `sql/01_schema.sql`: 테이블 9개, 실행할 때마다 `DROP` 후 `CREATE` |
| 뷰 | `sql/02_view.sql`: `v_district_safety` (4대 지표 + 위험유형 R1~R4 판정) |
| 적재기 | `python -m common.load_mysql`: CSV/원본 → 9개 테이블 → 뷰 → MySQL↔CSV 대조 |
| 앱 | MySQL 연결이 없으면 CSV로 같은 계산을 하는 **CSV 모드**로 동작 |
| 실제 DB | **아직 없음** (`--dry-run`만 실행해 봤고 `.env`도 없었음) |

위험유형 이름·색·아이콘(R1~R4)은 앱 코드 `common/constants.py`에만 있고 DB에는 없었다.
그래서 `risk_stage_map.risk_type_code`가 참조할 테이블이 없어 오타 코드가 들어가도 DB가 막지 못했다.

## 1. 외부에서 받은 적재 코드 검토 (실행하지 않고 읽기만)

팀에서 받은 코드: 적재 스크립트 1개 + `01_schema.sql`, `02_view.sql` 수정본.

**좋은 점 (가져오기로 함)**
1. `risk_types`를 실제 테이블로 만들고 `risk_stage_map`에 FK를 걸었다.
2. 기준 데이터(시도 17, 단계 5, 연결 8, 위험유형 4)를 SQL 파일 안에 시드로 넣어 SQL만 봐도 값이 보인다.
3. `CREATE TABLE IF NOT EXISTS` + `ON DUPLICATE KEY UPDATE`라 다시 실행해도 기존 테이블을 지우지 않는다.
4. 뷰에서 유형 이름·아이콘까지 바로 나온다 (Workbench 시연에 좋음).

**문제점 (가져오지 않음)**
- 전체사고·사망·부상 수를 **0으로 채움**: 치사율이 전부 0이 되어 위험유형이 R1/R2로만 나온다.
  나중에 메모리에서 재현해 보니 2025년이 **R2 133곳 / R1 96곳**으로 쏠렸다 (정상: R1 43 · R2 78 · R3 53 · R4 55).
- 뷰 컬럼 이름 변경(`acc_per_10k_cars`→`acc_per_10k_veh`)과 `sido_type` 누락으로 앱 MySQL 모드가 깨진다.
- 반올림한 값으로 판정하고, 분모가 0이면 NULL 대신 0을 넣는다.
- `geojson_key`에 실제 GeoJSON 코드 대신 지역 이름을 넣는다.
- 접속 정보(계정·비밀번호·DB명)가 코드에 박혀 있고, 실행할 때 `sql/02_view.sql`을 덮어쓴다.

**결론**: 정확도와 검증은 기존 구조를 기준으로 두고, 받은 코드의 장점 1~4만 붙인다.

## 2. 설계 결정

| 결정 | 선택 | 이유 |
|---|---|---|
| 위험유형 값의 원본 | `common/constants.py` | 앱 화면 색·아이콘이 이미 검증(색각 이상 대비)된 값. DB 시드를 여기서 **생성**해 두 곳이 어긋나지 않게 함 |
| 시드 위치 | `01_schema.sql` 맨 아래 SEED 블록 | 받은 코드의 장점 2. 단 손으로 고치지 않고 `python -m common.seed_sql --write`로만 생성 |
| 시드와 상수의 동기화 | 검증 항목으로 강제 | 한쪽만 고치면 `verify_data`와 적재기가 실패 |
| 재실행 방식 | 기본은 안전 모드, 초기화는 `--reset` 옵션 | 받은 코드의 장점 3 + `IF NOT EXISTS` 함정 대비 |
| `IF NOT EXISTS` 함정 | 적재기가 `information_schema`로 컬럼 구성 검사 | 옛 구조 테이블이 있으면 조용히 넘어가지 않고 `--reset`을 안내하며 멈춤 |
| 데이터 테이블 6개 | 한 트랜잭션에서 비우고 다시 넣기 | 중간 실패 시 이전 데이터가 그대로 남음 |
| 판정 기준 | 반올림 **전** 값, 분모 0은 NULL | 기존 설계 유지 (경계값 오판 방지) |
| 뷰의 유형 이름 | `LEFT JOIN risk_types` | 받은 코드의 장점 4. `JOIN`이면 기준표에 행이 빠질 때 시군구 행이 사라지므로 `LEFT JOIN` |
| 뷰 컬럼 이름 | 기존 이름 유지 + `risk_label`, `risk_icon` 추가 | 앱 호환 |
| DB 이름 | `silverdrive` 전용 DB | 수업 실습 DB(`menudb`)와 섞이지 않게 |

## 3. 작업 순서와 각 단계의 검증

### 3-1. 기준선 측정 (변경 전)
- `python -m common.verify_data` → **32/32 통과**
- `python -m common.load_mysql --dry-run` → 9개 테이블 행 수·VARCHAR 길이 통과
- 로컬 MySQL 버전 확인: 접속 인사 패킷으로 **8.4.13** 확인 (시드에 쓰는 `INSERT … AS new ON DUPLICATE KEY UPDATE` 문법은 8.0.19 이상 필요)

### 3-2. ETL에 `risk_types` 추가 (`registrations/etl.py`)
- `build_risk_types()`, `build_faq_stages()`, `build_risk_stage_map()`, `build_seed_tables()` 추가
- `TABLE_ORDER`에 `risk_types` 추가 (FK 순서: `risk_types` → `faq_stages` → `risk_stage_map`)
- `SEED_TABLES`(기준 4개)와 `DATA_TABLES`(데이터 6개)로 구분

### 3-3. 시드 생성기 (`common/seed_sql.py`, 새 파일)
- `constants.py` → `INSERT … AS new ON DUPLICATE KEY UPDATE` 문 생성 → `01_schema.sql`의 `SEED BEGIN/END` 사이에 기록
- `python -m common.seed_sql`(확인) / `--write`(갱신)

### 3-4. 스키마 (`sql/01_schema.sql`, `sql/00_reset.sql`)
- 모든 테이블을 `CREATE TABLE IF NOT EXISTS`로 바꾸고 맨 위의 `DROP` 블록을 제거
- `risk_types` 테이블 추가, `risk_stage_map`에 `fk_rsm_risk` FK 추가
- 기존 장점(InnoDB, utf8mb4, `FULLTEXT ngram`, `UNIQUE(risk_type_code, recommend_priority)`)은 유지
- `DROP` 문은 `sql/00_reset.sql`로 분리해 `--reset`일 때만 실행

### 3-5. 뷰 (`sql/02_view.sql`)
- 판정 로직(CASE)은 그대로 `judged` CTE로 감싸고, 바깥에서 `LEFT JOIN risk_types`로 `risk_label`, `risk_icon` 추가

### 3-6. CSV 모드 계산 (`registrations/analytics.py`)
- 뷰와 똑같이 `risk_types`를 left merge해서 `risk_label`, `risk_icon` 컬럼 추가 (두 모드의 결과를 1:1로 유지)

### 3-7. 검증 항목 추가 (`common/integrity.py`) → **38/38 통과**
| 새 검사 | 무엇을 막나 |
|---|---|
| 전체사고·사망·부상 연도별 합계 > 0 | 받은 코드처럼 0으로 채우는 실수 |
| 연도마다 위험유형 4종 모두 등장 | 판정이 한쪽으로 쏠리는 오류 |
| `risk_types` 4행 · 판정 코드·연결표 코드 모두 포함 | 기준표 누락 (CSV 모드에서의 FK 검사) |
| 뷰의 `risk_label` 채움 1,374/1,374 | LEFT JOIN 누락 |
| `01_schema.sql` SEED = `constants.py` | 한쪽만 고치는 실수 |
| SQL↔CSV 유형 이름 일치 | SQLite에서 실제 뷰 SQL을 돌려 pandas 결과와 대조 |

**검사가 실제로 실패를 잡는지 확인 (일부러 망가뜨려 보기, 메모리에서만)**
- 사고·사망·부상을 0으로 바꿈 → 8개 검사 실패, 2025년 분포 R2 133 / R1 96 (받은 코드의 문제 재현)
- `risk_types` 한 행 삭제 → 기준표 검사·이름 채움 검사 실패 (1,098/1,374)
- `constants.py`의 이름만 바꿈 → SEED 일치 검사 실패

### 3-8. 적재기 (`common/load_mysql.py`)
- `--reset` 옵션 추가
- Phase 2: 스키마·시드 실행 → **컬럼 구성 검사** → **기준표 = constants.py 검사**
- Phase 3: 데이터 6개 테이블을 한 트랜잭션에서 `DELETE` (FK 역순) → `INSERT` (FK 순) → 커밋
- dry-run에도 SEED 일치 검사 추가 → 10개 테이블 · 길이 · 시드 모두 통과

### 3-9. 앱 화면 점검 (CSV 모드)
- 6개 화면(홈·진단·비교·추이·Q&A·방법론)을 Streamlit AppTest로 실행 → 모두 예외 없음

### 3-10. 실제 MySQL 적재
**접속 준비에서 생긴 일 (다음에 같은 실수를 막기 위해 기록)**
1. 계정·비밀번호가 `.env`가 아니라 `.env.example`(GitHub에 올라가는 양식 파일)에 입력돼 있었다.
   → 두 줄을 `.env`로 옮기고 `.env.example`은 `git checkout`으로 원래대로 되돌림. 비밀번호는 화면에 출력하지 않음.
   → **규칙: 실제 값은 `.env`에만. `.env.example`은 빈 양식.**
2. 수업 계정 `skn_ai`는 `employeedb`, `menudb`에만 권한이 있어 `silverdrive`를 만들 수 없었다 (`1044 Access denied`).
   `menudb`에는 수업 실습 테이블 20개가 있어서 섞지 않기로 하고, root로 아래 두 줄을 직접 실행해 전용 DB와 권한을 만듦.
   ```sql
   CREATE DATABASE IF NOT EXISTS silverdrive DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
   GRANT ALL PRIVILEGES ON silverdrive.* TO 'skn_ai'@'%';
   ```

**적재 결과 (`python -m common.load_mysql`, 2.4초)**
- Phase 2: 10개 테이블 컬럼 구성 일치 ✅ · 기준 테이블 4개 = `constants.py` ✅
- Phase 3: 데이터 6개 테이블 한 트랜잭션 적재 ✅
- Phase 4: 10개 테이블 행 수 모두 기대값과 일치 ✅, MySQL↔CSV 대조 6개 항목 모두 통과
  (지표 최대 오차 0.000000, 위험유형 1,374/1,374, 유형 이름 1,374/1,374, 의성군 맞춤 FAQ 5건, LAG 229개 지역)

**추가로 확인한 것**
| 확인 | 결과 |
|---|---|
| 같은 명령 2회차 재실행 | ✅ 오류 없이 통과 (다시 실행해도 안전) |
| FK 개수·이름 | 8개 (기존 7 + `fk_rsm_risk`) |
| FULLTEXT ngram / `UNIQUE(risk_type_code, recommend_priority)` / 콜레이션 | ✅ / ✅ / 전 테이블 `utf8mb4_0900_ai_ci` |
| 2025년 위험유형 분포 (뷰에서 이름까지) | ⛔ 복합 고위험 43 · ⚠️ 치명사고 주의 78 · 🚦 도심 다발형 53 · ✅ 상대 안정형 55 |
| 경북 의성군 2025 | 3.394건(평균 4.232) · 치사율 6.25%(평균 1.84%) → R2 치명사고 주의 ✅ |
| 이모지 저장·조회 | ✅ 깨지지 않음 |
| FK가 실제로 막는지 (트랜잭션 후 롤백) | 없는 유형 `R9_TYPO`, 없는 단계 `S9` 모두 `1452` 오류로 거부 ✅ |
| 구조 불일치 감지 (기대 컬럼에 가짜 컬럼을 넣어 봄) | `risk_types: 없는 컬럼 ['fake_col']` 보고 ✅ |
| 시드 변조 감지 (기대값의 이름을 바꿔 봄) | `risk_types: … 값 불일치` 보고 ✅ |
| 앱 MySQL 모드 | 사이드바 출처 MySQL, 6개 화면 모두 예외 없음 ✅ |
| 앱 정합성 검사 | CSV 38/38 · **MySQL 모드 42/42** ✅ |

**검증하다 발견한 내 실수**: 설계서에 "FK 총 9개"라고 적었는데 실제 DB를 조회해 보니 8개였다 → 설계서 수정.
문서에 적은 숫자도 DB에서 다시 확인해야 한다는 교훈.

### 3-11. 문서·ERD 정리
- `docs/DB_설계서.md`: 10개 테이블, 설계 원칙 5·6 추가, Mermaid ERD에 `risk_types`, FK 8개, 시드 표시
- `README.md`: `--reset`, 새 파일(`00_reset.sql`, `seed_sql.py`, 이 문서), 검사 수 38/42
- 앱 '데이터·방법론' 화면: ER 다이어그램에 `risk_types`, 10개 테이블 설명
- ERDCloud: `위험유형 (제안)` → `위험유형`, 설계 메모·뷰 메모를 실제 구현 기준으로 수정
  (`docs/images/ERD_ERDCloud.png`는 메모 문구가 바뀌었으므로 다시 캡처해서 교체 필요)
- 발표용 설명 페이지(Claude 아티팩트 "SilverDrive DB 구조도"): 테이블 10개 · 적재 행 3,460 · `risk_types`를 '제안'에서
  실제 기준 테이블로, 적재 순서에 SQL 시드와 `--reset`, 마지막 '제안' 상자는 '반영 완료' 설명으로 교체

### 3-12. 실행 중인 앱 재시작
- `http://localhost:8501`의 앱은 DB 작업 전(12:29)부터 떠 있어 바뀐 코드와 `.env`를 몰랐다 → 종료 후 프로젝트 폴더에서 다시 실행
- 다시 띄운 앱은 `.env`를 읽어 **MySQL 모드**로 동작 (사이드바 '데이터 소스: MySQL 연결됨', 방법론 화면 정합성 42/42)
- `.env`를 지우거나 `SILVERDRIVE_FORCE_CSV=1`로 두면 예전처럼 CSV 모드로 돌아간다

### 3-13. 최종 산출물 정리 (브랜치 `feat/final-deliverables`, 2026-12-11)

| 순서 | 한 일 | 검증 |
|---|---|---|
| 1 | UI_v4 화면(`app.py`, `ui/`)을 최종 Streamlit으로 통합. `common/`·`registrations/`·`sql/`·`method.py`는 v4보다 새로운 현재 버전(10개 테이블) 유지 | verify_data 38/38, CSV·MySQL 모드 6개 화면 AppTest 예외 0 |
| 2 | 다른 Streamlit 사본 정리: Gemini 보관 worktree 제거 (브랜치 `archive/gemini-streamlit-app`은 로컬에 남김) | `git worktree list` 1개 |
| 3 | 제조사 FAQ Selenium 수집기 `faq/crawl_makers.py` (팀 브랜치에는 BS4 코드만 있었음) | 실행 결과 80건, 빈 답변 0 |
| 4 | `common/export_db.py`로 DB → CSV (`data/DB_내보내기/`, 11개 파일) | 모든 파일 행 수 = `COUNT(*)` |
| 5 | 논리 / 물리 ERD 분리, 물리 ERD는 `information_schema`에서 자료형을 그대로 옮김, `docs/DB_설계서.pdf` 생성 | PDF 8쪽, ERD 글자 잘림 없음 |
| 6 | 앱 수행 화면 6장 캡처 (DB 계정명은 가림), README를 제출 양식으로 재작성 | README 상대 링크 전부 존재 |

판단 메모
- 기아 FAQ의 하위 탭이 개편돼 원래 데이터의 '차량 정비 - 안전' 탭이 없어졌다. 수집기 기본값을 '차량 정비'·'TOP 10'으로 바꾸고, 하위 탭은 옵션으로 남겼다.
- Mermaid 렌더링 전에 웹 글꼴이 다 내려오지 않으면 칸 너비가 좁게 계산돼 글자 끝이 잘린다 → `document.fonts.load` 뒤에 그린다.
- Markdown에서 `R1~R4 … S1~S5`처럼 물결표가 두 번 나오면 취소선이 된다 → 설계서는 `–`로 바꿨다.

### 3-14. 프로젝트 이름 확정 · 화면 다듬기 (2026-12-14)

| 순서 | 한 일 | 검증 |
|---|---|---|
| 1 | 프로젝트 이름을 **우리 동네 건강검진**으로 확정 — 앱 제목·로고·README·설계서·실행 스크립트·SQL 주석에 반영 | 6개 화면 AppTest 예외 0 |
| 2 | 화면의 이모지를 Streamlit 내장 Material Symbols 선 아이콘으로 교체 (DB `risk_icon`·`stage_icon` 값은 그대로, 화면용 이름만 `constants.py`의 `mi`에 추가) | `seed_sql` 시드 = constants.py 일치 |
| 3 | 홈 개편: 제목 변경, 예시 문장 삭제, 위험유형 분포를 위로 · "한눈에 보는 6년"은 펼침 메뉴, "이렇게 활용하세요"는 진단 화면 제목 옆 3단계 표시로 이동 | 수행 화면 6장 다시 캡처 |
| 4 | 발표 자료(`docs/발표자료/`)와 시연 영상 링크, 팀원 역할을 README에 반영 | README 상대 링크 전부 존재 |

판단 메모
- DB 이름 `silverdrive`와 환경변수 `SILVERDRIVE_*`는 바꾸지 않았다. 바꾸면 팀원들의 `.env`와 이미 만든 MySQL DB를 다시 맞춰야 한다.
- `docs/기획/`의 초기 문서와 `data/` 안의 파일은 진행 과정 기록·읽기 전용이라 예전 이름을 그대로 둔다.

---

## 4. 다시 만들 때 순서 (요약)

```bash
cp .env.example .env                       # MYSQL_USER / MYSQL_PASSWORD 입력, DB는 silverdrive
python -m common.verify_data               # CSV 기준 정합성 (38개 항목, 앱에서는 MySQL 모드 42개)
python -m common.load_mysql --dry-run      # DB 접속 없이 행 수·길이·시드 점검
python -m common.load_mysql                # 스키마·시드 → 데이터 → 뷰 → MySQL↔CSV 대조
python -m common.load_mysql --reset        # 구조를 바꿨을 때만 (10개 테이블을 지우고 새로 만듦)
python -m common.export_db                 # DB → CSV (data/DB_내보내기/)
python docs/build_docs.py                  # ERD PNG · 설계서 PDF
```

위험유형·단계 이름이나 색을 바꿀 때는 `common/constants.py`를 고친 뒤 `python -m common.seed_sql --write`를 실행한다.
연결표(`risk_stage_map`)에서 행을 **지우거나** 순위를 맞바꿨다면, 시드는 추가·갱신만 하므로 `--reset`으로 다시 만든다.
