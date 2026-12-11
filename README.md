# 🛡️ SilverDrive Korea (실버드라이브 코리아)

**전국 고령운전 안전진단 & 면허·차량 통합 가이드** — SKN39 1차 프로젝트 1팀

전국 229개 시군구 × 2020–2025년 공공데이터로 우리 지역의 고령운전 위험 구조를 진단하고,
그 결과에 맞는 면허·차량·반납 정보(공공·제조사 FAQ)를 바로 연결하는 Streamlit 서비스입니다.

```
데이터(지도·지표)  →  진단(위험유형 R1~R4 · 6년 변화)  →  행동(맞춤 Q&A S1~S5)
```

## 빠른 시작

```bash
# 1) 패키지 설치 (둘 중 하나)
uv sync                          # 팀 공용 환경 (pyproject.toml + uv.lock)
pip install -r requirements.txt  # 앱 실행에 필요한 최소 패키지

# 2) 실행 — 반드시 프로젝트 루트에서 (.streamlit/config.toml 테마가 적용됩니다)
streamlit run app.py
```

기본은 **CSV 모드**입니다. `data/`의 정제·원본 CSV를 MySQL 뷰와 *같은 조인·계산식*으로 처리하므로 DB 없이도 모든 화면이 동작합니다.

### MySQL 모드 (선택)

```bash
cp .env.example .env               # MYSQL_HOST / PORT / USER / PASSWORD / DATABASE 입력 (.env 는 커밋되지 않음)
python -m common.load_mysql --dry-run   # DB 접속 없이 적재할 행 수·컬럼 길이만 점검
python -m common.load_mysql             # 스키마·시드 → 10개 테이블 → 뷰 → MySQL↔CSV 검증
python -m common.load_mysql --reset     # 구조를 바꿨을 때만: 10개 테이블·뷰를 지우고 새로 만든 뒤 적재
streamlit run app.py                    # 사이드바에 'MySQL 연결됨' 표시
```

연결에 실패하면 이유를 사이드바에 보여 주고 자동으로 CSV 모드로 전환합니다.

### 데이터 검증 · FAQ 수집

```bash
python -m common.verify_data      # 정합성 38개 항목 검사 (하나라도 실패하면 종료 코드 1)
python -m faq.crawl_kotsa         # TS 한국교통안전공단 FAQ 수집 → data/raw/faq/kotsa_faq.csv
```

## 폴더 구조

```
SKN-1st-1Team/
├── README.md              # 프로젝트 안내 (이 문서)
├── .env.example           # 환경 설정 예시 (MySQL 접속 정보) → .env 로 복사
├── .gitignore             # Git에서 제외할 파일 (.env, 캐시 등)
│
├── docs/                  # 설계 문서
│   ├── DB_설계서.md        #   ERD · 테이블 명세 · 뷰 · 쿼리 · 데이터 보정 내역
│   ├── DB_구축과정.md      #   DB를 만든 순서 · 판단 근거 · 단계별 검증 기록
│   ├── images/            #   ERD 이미지 (ERD_ERDCloud.png)
│   └── 기획/               #   주제 비교 · 첫 회의 · B안 중간/최종 계획 · 통합 명세서 · 크롤링 체크리스트
├── data/                  # 수집 데이터 (원본/ · 정제완료/ 는 읽기 전용, 설명은 data/데이터_설명서.md)
│   └── raw/faq/           #   크롤러 실행 결과
├── notebooks/             # 수집과 전처리 실험 (TS 교통안전공단 FAQ 크롤링 테스트)
│
├── sql/                   # DB 테이블과 제약조건
│   ├── 00_reset.sql       #   --reset 일 때만 실행 (10개 테이블·뷰 DROP)
│   ├── 01_schema.sql      #   10개 테이블 (InnoDB · utf8mb4 · FK · FULLTEXT ngram) + 기준 데이터 시드
│   ├── 02_view.sql        #   VIEW v_district_safety (4대 지표 + 위험유형 판정)
│   └── 03_app_queries.sql #   앱이 실행하는 쿼리 (ROW_NUMBER 추천 · LAG 급상승)
├── common/                # 공통 설정
│   ├── paths.py · constants.py   # 경로 · 지표/위험유형/단계 정의 · 색상
│   ├── repository.py      #   MySQL 우선 → 실패 시 CSV 폴백 (같은 인터페이스)
│   ├── geo.py             #   GeoJSON 250 → 229 (일반구 경계 병합 + 단순화, 디스크 캐시)
│   ├── integrity.py       #   정합성 검사 + SQL↔pandas 1:1 대조
│   ├── load_mysql.py      #   MySQL 적재 (python -m common.load_mysql)
│   ├── seed_sql.py        #   constants.py → 01_schema.sql 기준 데이터 시드 생성·확인
│   └── verify_data.py     #   정합성 검사 실행 (python -m common.verify_data)
│
├── registrations/         # 자동차 등록 통계 수집, 저장, 조회
│   ├── etl.py             #   원본·정제 CSV → MySQL 10개 테이블과 같은 표 (군위군 보정 등)
│   └── analytics.py       #   v_district_safety 계산 · 위험유형 · LAG 변화량 · 급상승 · 맞춤 추천
├── faq/                   # 기업 FAQ 수집, 저장, 검색
│   ├── crawl_kotsa.py     #   TS 교통안전공단 FAQ 수집기 (BS4 · robots.txt 확인 · 실패 기록)
│   ├── preprocess.py      #   10개 파일 통합 · 연락처 마스킹 · 중복 제거 · S1~S5 분류
│   └── search.py          #   태그 · 단계 · 기관 · 수집방식 · 키워드 검색
│
├── ui/                    # Streamlit 화면별 코드
│   ├── views/             #   home · diagnose · compare · trend · faq · method
│   ├── store.py           #   캐시 계층 (st.cache_data / cache_resource)
│   ├── components.py · charts.py · insights.py
│   └── assets/            #   로고
└── app.py                 # 앱 실행과 화면 선택 (상단 내비게이션 · 사이드바)
```

## 화면 구성

| 메뉴 | 핵심 기능 |
|---|---|
| 🏠 홈 | 방문 목적별 빠른 시작(보호자 · 지자체 · 고령 운전자), 2025 전국 KPI(6개년 추이), 위험유형 분포 |
| ① 🗺️ 우리 지역 안전진단 | **지도 클릭 또는 검색**으로 지역 선택, 지도 표시 정보(위험유형 / 비율 4종 / 건수 4종), 진단 리포트(4대 지표 · 전국 평균 대비 · 순위 · 한 줄 코멘트 · 소표본 경고 · 6년 추이), **위험유형 맞춤 FAQ 5건**, 순위표(행 선택 · CSV 내려받기) |
| ② ⚖️ 두 지역 안전 비교 | 추천 비교 3종, A⇄B 교체, 자동 요약, 6대 지표 막대 / 레이더, 6개년 추이 겹쳐 보기, 시도 면허·차주 연령 구성 |
| ③ 📈 6개년 위험 변화·경보 | 4사분면 산점도(전국 평균 십자선 · **2020→2025 궤적** · 소표본 토글), 위험유형 구성 변화, **급상승 Top 10**(LAG), 위험유형 악화 지역 |
| ④ 💬 면허·차량·반납 Q&A | 상황 태그, 5단계 · 기관 · 수집방식 · 키워드 필터, 검색어 하이라이트, 마스킹 표시, 출처 링크 |
| 🔍 데이터·방법론 | 정합성 검사 결과, 지표·위험유형 규칙, 데이터 보정 내역, ER 다이어그램, MySQL 설정법 |

사이드바: 빠른 시작 버튼, **큰 글씨 모드**(어르신용 글자·차트 확대), 데이터 소스 상태(MySQL/CSV · 폴백 사유).

## 데이터 정합성 (앱 실행 시 자동 검사 — CSV 38/38, MySQL 42/42 통과)

- **군위군**: 사고 원본 1912 → 2235 통일. 2023년은 편입 전후 두 행(17건 + 28건)으로 나뉘어 있어 합산(정제본 45건과 일치)
- 229개 시군구 합계 = 전국합계 CSV (6개년 차이 0), 17개 시도 합 = '전국' 행 (테이블에는 '전국' 제외)
- GeoJSON 250 → 229: 일반구 11개 시 경계 병합, `세종시` · `인천 남구` · `군위군` 보정
- FAQ 252 → 중복 7건 제거 → 245건, 연락처 30건 마스킹, 남은 패턴 0
- SQL 뷰·쿼리 ↔ pandas: 1,374행 지표 오차 0, 위험유형 1,374/1,374 일치

**명세서와 다른 점** — 전남 곡성군은 명세서 예시에서 '치명사고 주의(R2)'지만, 같은 판정 규칙으로 계산하면
2020–2024년 R2 → **2025년 R1(복합 고위험)** 입니다(1,000명당 사고 5.61건 > 전국 4.23건).
규칙을 그대로 적용하고 추이 화면에서 'R2 → R1 전환' 사례로 보여 줍니다.

## 데이터 출처

도로교통공단(시군구별 교통사고) · 행정안전부/KOSIS(주민등록인구) · 국토교통부(자동차 등록현황) · 경찰청(운전면허 통계) ·
한국교통안전공단 · 자동차365 · 현대자동차 · 기아 FAQ. 자세한 파일 목록은 [`data/데이터_설명서.md`](data/데이터_설명서.md).

## 협업 규칙

- `main`에 직접 커밋/푸시하지 않습니다 — `feat/...` 브랜치 → Pull Request.
- `data/원본/`, `data/정제완료/`는 읽기 전용입니다. 새 수집 결과는 `data/raw/`에 저장합니다.
- 접속 정보는 `.env`에만 적습니다 (`.env`는 커밋되지 않음).
