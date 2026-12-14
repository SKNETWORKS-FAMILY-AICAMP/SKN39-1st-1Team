# 우리 동네 건강검진

**우리 동네 교통안전, 검진 결과를 확인해보세요.**
전국 229개 시군구 고령운전 교통안전 진단 & 면허·차량 통합 안내 서비스 — SKN39 1차 프로젝트 1팀

[![시연 영상](https://img.youtube.com/vi/DaXu8No-aDw/sddefault.jpg)](https://www.youtube.com/watch?v=DaXu8No-aDw)

[시연 영상 보기 (YouTube, 2분 58초)](https://www.youtube.com/watch?v=DaXu8No-aDw) · 발표 자료 [`docs/발표자료/SKN39-1st-1Team.pdf`](docs/발표자료/SKN39-1st-1Team.pdf)


---

## 1. 팀 소개 : 

### 팀명: `ONE 팀`

| 이름 | 역할 | GitHub |
|---|---|---|
| 손민우 | PM · DB 설계 · Streamlit 설계 · 검수 | [@pokemm33](https://github.com/pokemm33) |
| 윤지수 | 데이터 수집 · 크롤링 · DB 초안 일부 설계 | [@0ir4mr3pu5](https://github.com/0ir4mr3pu5) |
| 정환진 | 데이터 전처리 · 분석 | [@zeronine714](https://github.com/zeronine714) |
| 조현진 | 데이터 수집 및 전처리 · Streamlit 기반 UI 개선 | [@elviscabar](https://github.com/elviscabar) |
| 조휘지 | 시연영상  | [@glanceme89-collab](https://github.com/glanceme89-collab) |

작업 흐름: 기획 · DB 설계 → 수집 · 크롤링 → 전처리 · 분석 → 서비스 화면


---

## 2. 프로젝트 개요

### 프로젝트 명

**우리 동네 건강검진** — 건강검진처럼, 우리 동네의 고령운전 교통안전을 진단하고 결과에 맞는 처방(안전 정보)까지 안내합니다.

> 우리 부모님이 사는 지역, 운전하기에 안전할까요?

### 프로젝트 소개

전국 **229개 시군구 × 2020–2025년** 공공데이터(인구 · 자동차 등록 · 교통사고 · 운전면허)를 MySQL에 모아
지역마다 고령운전 위험 구조를 **4가지 위험유형**으로 진단하고, 그 결과에 맞는 **면허 · 차량 · 반납 정보**
(공공기관 + 자동차 제조사 FAQ 245건)를 바로 연결해 주는 Streamlit 서비스입니다.

### 프로젝트 필요성 (배경)

우리 DB에 적재한 2020년 → 2025년 전국 값입니다 (`v_district_safety`, `sido_elderly_license`).

| 항목 | 2020 | 2025 | 증가 |
|---|---:|---:|---:|
| 65세 이상 인구 | 849.6만 명 | 1,084.1만 명 | **+27.6%** |
| 65세 이상 운전면허 소지자 | 368.3만 명 | 563.3만 명 | **+53.0%** |
| 고령운전자 교통사고 | 31,072건 | 45,873건 | **+47.6%** |
| 고령운전자 사고 사망자 | 720명 | 843명 | +17.1% |
| 전체 자동차 등록대수 | 2,436.6만 대 | 2,651.5만 대 | +8.8% |

- 고령 운전자와 사고는 **인구보다 빠르게** 늘고 있습니다.
- 그런데 위험의 모습은 지역마다 다릅니다. 도심은 사고가 **잦고**, 농촌은 사고가 나면 **치명적**입니다.
  전국 평균 한 숫자로는 "우리 지역에 무엇이 필요한지"를 알 수 없습니다.
- 정작 필요한 정보(75세 적성검사, 치매 진단서, 면허 자진반납 혜택, 차량 경고등 대처)는
  여러 기관 · 제조사 사이트에 흩어져 있습니다.

### 프로젝트 목표

1. 229개 시군구의 고령운전 지표 4종(1,000명당 사고, 차량 1만 대당 사고, 치사율, 고령사고 비중)을 **같은 기준으로** 계산합니다.
2. 전국 평균과 비교해 지역을 **R1 복합 고위험 · R2 치명사고 주의 · R3 도심 다발형 · R4 상대 안정형**으로 진단합니다.
3. 위험유형마다 먼저 챙길 **안전 단계(S1–S5)** 와 FAQ를 추천합니다.
4. 수집 → 정제 → MySQL 저장 → 조회 전 과정을 코드로 재현할 수 있게 만들고, 매 단계 정합성을 자동으로 검사합니다.

### 주요 기술

| 구분 | 기술 · 패키지 | 프로젝트 내 역할 |
|---|---|---|
| DBMS | MySQL 8.4 | 관계형 데이터 저장 · 관리 |
| 데이터 처리 | Python, pandas, NumPy | 전처리 · 분석 · 데이터 변환 |
| DB 연동 | PyMySQL (없으면 mysql-connector-python) | Python과 MySQL 연결 |
| SQL 분석 | JOIN, CTE, CASE, VIEW, ROW_NUMBER, LAG | 통계 통합 · 위험 판정 · 추천 |
| 웹 수집 | Requests, BeautifulSoup4, Selenium | FAQ 웹페이지 수집 |
| 지도 데이터 | GeoJSON, NumPy | 행정경계 매핑 · 좌표 처리 |
| 한국어 검색 | MySQL FULLTEXT ngram | FAQ 전문 검색 |
| 화면 구현 | Streamlit, Plotly | 통계 대시보드 · 시각화 |

---

## 3. 데이터 수집 방법

| 구분 | 출처 | 수집 방법 | 코드 · 위치 |
|---|---|---|---|
| 65세 이상 인구 | 행정안전부 · KOSIS | 통계 파일 내려받기 | `data/원본/인구/` |
| 자동차 등록 현황 (시군구 · 연령별) | 국토교통부 | 통계 파일 내려받기 | `data/원본/자동차등록/` |
| 고령운전자 교통사고 | 도로교통공단 | 통계 파일 내려받기 | `data/원본/사고/` |
| 운전면허 소지자 | 경찰청 | 통계 파일 내려받기 | `data/원본/면허/` |
| 시군구 경계 | 공개 GeoJSON | 파일 내려받기 | `data/원본/지도/` |
| 공공기관 FAQ (TS 한국교통안전공단) | 정적 HTML | **requests + BeautifulSoup** | [`faq/crawl_kotsa.py`](faq/crawl_kotsa.py), 실험 [`notebooks/`](notebooks/) |
| 제조사 FAQ (현대자동차 · 기아) | 동적 페이지 (Vue) | **Selenium** (headless Chrome) | [`faq/crawl_makers.py`](faq/crawl_makers.py) |

**수집 원칙**: 수집 전 robots.txt 확인 · 요청 간격 두기 · 공개 FAQ만 수집 · 행마다 출처 URL과 수집 시각 저장 ·
전화번호 / 이메일은 `[연락처 마스킹]`으로 치환 (`faq/preprocess.py`). 크롤러 결과는 `data/raw/faq/`에 저장하고,
`data/원본/` · `data/정제완료/`는 읽기 전용으로만 씁니다.

**저장 → 내보내기**: `python -m common.load_mysql`로 MySQL에 적재한 뒤, `python -m common.export_db`로
DB의 10개 테이블과 뷰를 CSV로 내보냅니다 → [`data/DB_내보내기/`](data/DB_내보내기/) (행 수 = `COUNT(*)` 검사 통과).

---

## 4. DB 설계 (논리 / 물리 ERD)

설계 문서: [`docs/DB_설계서.pdf`](docs/DB_설계서.pdf) (A4 8쪽) · 원문 [`docs/DB_설계서.md`](docs/DB_설계서.md) ·
구축 과정 기록 [`docs/DB_구축과정.md`](docs/DB_구축과정.md)

MySQL 8.4 · InnoDB · `utf8mb4_0900_ai_ci` · **테이블 10개 + 뷰 1개** · FK 8개 · FULLTEXT(ngram) 한국어 검색

### 논리 ERD

개체와 관계만 표현합니다 (한글 업무 용어, 자료형 없음). 위험유형 ↔ 안전 단계의 다대다 관계는 연결 개체로 풀었습니다.

![논리 ERD](docs/images/ERD_논리.png)

### 물리 ERD

MySQL에 실제로 만든 테이블입니다 (자료형 · 길이 · PK/FK/UK · NOT NULL, `sql/01_schema.sql`과 1:1).
[ERDCloud에서 보기](https://www.erdcloud.com/d/gqaojegqfftbze4HQ)

![물리 ERD (ERDCloud)](docs/images/ERD_ERDCloud.png)

<details>
<summary>Mermaid 물리 ERD (information_schema 기준)</summary>

![물리 ERD (Mermaid)](docs/images/ERD_물리.png)

</details>

| 테이블 | 구분 | 행 수 | 내용 |
|---|---|---:|---|
| `sido_master` | 기준 (시드) | 17 | 17개 시도 |
| `sigungu_master` | 기준 | 229 | 표준 시군구 코드 · GeoJSON 키 |
| `district_pop_vehicle` | 연도별 통계 | 1,374 | 시군구 65세 이상 인구 · **자동차 등록대수** |
| `district_accidents` | 연도별 통계 | 1,374 | 시군구 전체 / 고령운전 사고 · 사망 · 부상 |
| `sido_elderly_license` | 연도별 통계 | 102 | 시도 65세 · 75세 이상 운전면허 |
| `sido_owner_age_reg` | 연도별 통계 | 102 | 시도 차주 연령대별 **자동차 등록** |
| `risk_types` | 기준 (시드) | 4 | 위험유형 R1–R4 |
| `faq_stages` | 기준 (시드) | 5 | 안전 단계 S1–S5 |
| `risk_stage_map` | 연결 (시드) | 8 | 위험유형 → 1·2순위 추천 단계 |
| `faq_items` | FAQ | 245 | 공공(BS4) · 제조사(Selenium) FAQ |
| `v_district_safety` | **뷰** | 1,374 | 4대 지표 + 전국 평균 + 위험유형 판정 (화면은 이 뷰만 조회) |

---

## 5. 주요 기능

### 고령운전 안전 대시보드 (홈 · ① 우리 지역 안전진단)

- **홈** — 방문 목적별(보호자 · 지자체 · 고령 운전자) 바로가기, 2025년 위험유형 분포, 접었다 펴는 "한눈에 보는 6년" 요약
- **사용 순서 안내** — 진단 화면 제목 옆에 ① 지역 확인 › ② 위험유형 판정 › ③ 맞춤 안내 (마우스를 올리면 설명)

- **전국 현황 조회** — 선택 연도의 65세 이상 인구, 고령운전 사고, 1,000명당 사고, 치사율, 사망자, 65세 이상 면허 소지자 KPI
- **연도별 추이 확인** — KPI마다 2020–2025 스파크라인과 전년 대비 증감, "사고는 고령 인구보다 빠르게 늘었습니다" 지수 차트
- **지역별 현황 비교** — 전국 229개 시군구 지도를 위험유형 / 비율 지표 4종 / 건수 지표로 색칠, 지도 클릭 또는 검색으로 지역 선택
- **위험유형별 현황 조회** — 연도별 R1–R4 시군구 수 분포
- **진단 리포트** — 선택 지역의 4대 지표 · 전국 평균 대비 배수 · 229곳 중 순위 · 6년 추이 · 위험유형 맞춤 FAQ 5건

### 지역별 고령운전 분석 (② 두 지역 비교 · ③ 6개년 위험 변화·경보)

- **두 지역 지표 비교** — 6대 지표 막대 / 레이더(전국 백분위), 자동 요약 문장, 6개년 추이 겹쳐 보기
- **시도 단위 비교** — 시도별 65세 · 75세 이상 면허 소지자, 차주 연령대(60·70·80·90세 이상)별 자동차 등록 구성
- **위험도 급상승 Top-N** — 시작 → 종료 연도 사이 1,000명당 사고 / 치사율 증가폭 Top 10 (`LAG()` 윈도우 함수)
- **위험유형 구성 비중 시각화** — 연도별 위험유형 구성 누적 막대, 2020–2025 6년 평균 기준 위험 4사분면 (고른 지역만 표시, 최대 6곳)
- **특정 지역의 연도별 변화** — 4사분면 위 6년 평균 점과 2020 → 2025 이동 궤적(소표본 연도 제외 선택), 위험유형이 나빠진 지역 목록

### 면허 · 차량 · 반납 Q&A (④)

- 상황 태그(#75세 적성검사, #치매진단서, #면허 자진반납 …), 5단계 · 기관 · 수집 방식(BS4 / Selenium) · 키워드 필터
- MySQL `FULLTEXT ... WITH PARSER ngram`으로 한국어 부분 검색, 연락처 마스킹 표시, 출처 링크

### 데이터 · 방법론

- 정합성 검사 결과(CSV 모드 38개 · MySQL 모드 42개 항목), 지표 · 위험유형 규칙, 데이터 보정 내역, DB 구조

사이드바: **빠른 시작 · 바로가기**(우리 지역 안전진단 · 두 지역 안전 비교 · 6개년 위험 변화·경보 · 면허·차량·반납 Q&A), **큰 글씨 모드**, 데이터 소스 상태(MySQL 연결 / CSV 모드).
아이콘은 이모지 대신 선 아이콘(Material Symbols, Streamlit 내장)을 써서 어떤 PC에서도 같은 모양으로 보입니다.

---

## 6. 실행 방법

### 6-1. 가장 쉬운 방법

- Windows: `run_windows.bat` 더블클릭 · macOS / Linux: `bash run_mac_linux.sh`
- 처음 한 번은 가상환경을 만들고 패키지를 설치합니다 (1–3분). 브라우저에서 http://localhost:8501 이 열립니다.

### 6-2. 직접 실행

```bash
# 1) 패키지 설치 (둘 중 하나) — Python 3.11 이상
uv sync                          # 팀 공용 환경 (pyproject.toml + uv.lock)
pip install -r requirements.txt  # 앱 · 크롤러에 필요한 패키지

# 2) 실행 — 반드시 프로젝트 루트에서
streamlit run app.py
```

기본은 **CSV 모드**입니다. `data/`의 CSV를 MySQL 뷰와 *같은 조인·계산식*으로 처리하므로 DB 없이도 모든 화면이 동작합니다.

### 6-3. MySQL 연동 (저장 · 조회)

```bash
cp .env.example .env                    # MYSQL_HOST / PORT / USER / PASSWORD / DATABASE 입력 (.env 는 커밋 금지)
python -m common.load_mysql --dry-run   # DB 접속 없이 적재할 행 수 · 컬럼 길이 점검
python -m common.load_mysql             # 스키마·시드 → 10개 테이블 → 뷰 → MySQL↔CSV 검증
python -m common.load_mysql --reset     # 구조를 바꿨을 때만: 테이블·뷰를 지우고 새로 만든 뒤 적재
streamlit run app.py                    # 사이드바에 'MySQL 연결됨' 표시
python -m common.export_db              # DB → CSV 내보내기 (data/DB_내보내기/)
```

연결에 실패하면 이유를 사이드바에 보여 주고 자동으로 CSV 모드로 전환합니다.

### 6-4. 수집 · 검증 · 문서

```bash
python -m faq.crawl_kotsa         # TS 한국교통안전공단 FAQ (BeautifulSoup) → data/raw/faq/kotsa_faq.csv
python -m faq.crawl_makers        # 현대자동차 · 기아 FAQ (Selenium, Chrome 필요) → data/raw/faq/maker_faq.csv
python -m common.verify_data      # 정합성 검사 (하나라도 실패하면 종료 코드 1)
python docs/build_docs.py         # ERD 이미지 · DB 설계서 PDF 다시 만들기
```

---

## 7. 수행 화면 캡처

### 시연 영상

[![시연 영상](https://img.youtube.com/vi/DaXu8No-aDw/sddefault.jpg)](https://www.youtube.com/watch?v=DaXu8No-aDw)

- 전체 영상 (2분 58초): https://youtu.be/cprKSFWFlSw
- [1:06](https://www.youtube.com/watch?v=DaXu8No-aDw&t=66s) 서울 강남구(R3 도심 다발형) vs 전남 나주시(R1 복합 고위험) 비교
- [2:40](https://www.youtube.com/watch?v=DaXu8No-aDw&t=160s) 데이터 · 방법론 — 정합성 검사 화면 (영상은 CSV 모드로 촬영해 CSV 검사 38개가 보입니다)

### 화면

| 홈 | ① 우리 지역 안전진단 |
|---|---|
| ![홈](docs/images/screens/01_홈.png) | ![우리 지역 안전진단](docs/images/screens/02_우리지역_안전진단.png) |
| **② 두 지역 안전 비교** | **③ 6개년 위험 변화·경보** |
| ![두 지역 비교](docs/images/screens/03_두지역_비교.png) | ![6개년 변화·경보](docs/images/screens/04_6개년_변화_경보.png) |
| **④ 면허·차량·반납 Q&A** | **데이터·방법론** |
| ![Q&A](docs/images/screens/05_QnA.png) | ![데이터·방법론](docs/images/screens/06_데이터_방법론.png) |

---

## 8. 폴더 구조

```
SKN-1st-1Team/
├── README.md              # 프로젝트 안내 (이 문서)
├── .env.example           # 환경 설정 예시 (MySQL 접속 정보) → .env 로 복사
├── .gitignore             # Git에서 제외할 파일 (.env, 캐시 등)
│
├── docs/                  # 설계 문서 · 발표 자료
│   ├── 발표자료/           #   발표 슬라이드 (pptx)
│   ├── DB_설계서.pdf / .md #   논리·물리 ERD · 테이블 명세 · 뷰 · 쿼리 · 데이터 보정 · 데이터 흐름
│   ├── DB_구축과정.md      #   DB를 만든 순서 · 판단 근거 · 단계별 검증 기록
│   ├── erd/               #   ERD 원본 (Mermaid: 논리 · 물리)
│   ├── images/            #   ERD 이미지 · screens/ 수행 화면 캡처
│   ├── build_docs.py      #   ERD PNG · 설계서 PDF 빌드
│   └── 기획/               #   주제 비교 · 첫 회의 · B안 중간/최종 계획 · 통합 명세서 · 크롤링 체크리스트
├── data/                  # 수집 데이터 (설명: data/데이터_설명서.md)
│   ├── 원본/ · 정제완료/   #   공공 통계 · FAQ 원본, 정제본 (읽기 전용)
│   ├── raw/faq/           #   크롤러 실행 결과 (kotsa_faq.csv · maker_faq.csv)
│   └── DB_내보내기/        #   MySQL 에서 내보낸 10개 테이블 + 뷰 CSV
├── notebooks/             # 수집과 전처리 실험 (TS 교통안전공단 FAQ 크롤링 테스트)
│
├── sql/                   # DB 테이블과 제약조건
│   ├── 00_reset.sql       #   --reset 일 때만 실행 (테이블·뷰 DROP)
│   ├── 01_schema.sql      #   10개 테이블 (InnoDB · utf8mb4 · FK · FULLTEXT ngram) + 기준 데이터 시드
│   ├── 02_view.sql        #   VIEW v_district_safety (4대 지표 + 위험유형 판정)
│   └── 03_app_queries.sql #   앱이 실행하는 쿼리 (ROW_NUMBER 추천 · LAG 급상승)
├── common/                # 공통 설정
│   ├── paths.py · constants.py   # 경로 · 지표/위험유형/단계 정의 · 색상
│   ├── repository.py      #   MySQL 조회 (PyMySQL) → 실패 시 CSV 폴백 (같은 인터페이스)
│   ├── load_mysql.py      #   MySQL 저장 (python -m common.load_mysql)
│   ├── export_db.py       #   MySQL → CSV 내보내기 (python -m common.export_db)
│   ├── seed_sql.py        #   constants.py → 01_schema.sql 기준 데이터 시드 생성·확인
│   ├── geo.py             #   GeoJSON 250 → 229 (일반구 경계 병합 + 단순화)
│   ├── integrity.py       #   정합성 검사 + SQL↔pandas 1:1 대조
│   └── verify_data.py     #   정합성 검사 실행 (python -m common.verify_data)
│
├── registrations/         # 자동차 등록 · 인구 · 사고 통계 정제, 지표 계산
│   ├── etl.py             #   원본·정제 CSV → MySQL 10개 테이블과 같은 표 (군위군 보정 등)
│   └── analytics.py       #   v_district_safety 계산 · 위험유형 · LAG 변화량 · 급상승 · 맞춤 추천
├── faq/                   # 기업 FAQ 수집, 저장, 검색
│   ├── crawl_kotsa.py     #   TS 교통안전공단 FAQ 수집기 (BeautifulSoup)
│   ├── crawl_makers.py    #   현대자동차 · 기아 FAQ 수집기 (Selenium)
│   ├── preprocess.py      #   10개 파일 통합 · 연락처 마스킹 · 중복 제거 · S1–S5 분류
│   └── search.py          #   태그 · 단계 · 기관 · 수집방식 · 키워드 검색
│
├── ui/                    # Streamlit 화면별 코드
│   ├── views/             #   home · diagnose · compare · trend · faq · method
│   ├── store.py           #   캐시 계층 (st.cache_data / cache_resource)
│   ├── components.py · charts.py · insights.py
│   └── assets/            #   로고 · 앱 아이콘 · 홈 일러스트
├── app.py                 # 앱 실행과 화면 선택 (상단 내비게이션 · 사이드바)
└── run_windows.bat · run_mac_linux.sh   # 한 번에 설치·실행
```

### 산출물 위치

| 산출물 | 위치 |
|---|---|
| 데이터베이스 설계 문서 (PDF) + ERD | `docs/DB_설계서.pdf`, `docs/images/ERD_논리.png` · `ERD_물리.png` · `ERD_ERDCloud.png` |
| 수집 데이터 (DB에서 내보낸 CSV) | `data/DB_내보내기/` |
| 웹 스크래핑 코드 (BeautifulSoup · Selenium) | `faq/crawl_kotsa.py` · `faq/crawl_makers.py` |
| Python ↔ MySQL 저장 · 조회 코드 | `common/load_mysql.py` · `common/repository.py` · `common/export_db.py` · `sql/` |
| Streamlit 화면 코드 | `app.py` · `ui/` |
| 발표 자료 · 시연 영상 | `docs/발표자료/고령운전자_교통안전_v6.pptx` · https://youtu.be/cprKSFWFlSw |

---

## 9. 데이터 정합성 (앱 실행 시 자동 검사 — CSV 38/38, MySQL 42/42 통과)

- **군위군**: 사고 원본 1912 → 2235 통일. 2023년은 편입 전후 두 행(17건 + 28건)을 합산(정제본 45건과 일치)
- 229개 시군구 합계 = 전국합계 CSV (6개년 차이 0), 17개 시도 합 = '전국' 행 (테이블에는 '전국' 제외)
- GeoJSON 250 → 229: 일반구 11개 시 경계 병합, `세종시` · `인천 남구` · `군위군` 보정
- FAQ 252 → 중복 7건 제거 → 245건, 연락처 30건 마스킹, 남은 패턴 0
- SQL 뷰 ↔ pandas: 1,374행 지표 오차 0, 위험유형 1,374/1,374 일치

---

## 10. 회고

> 팀원마다 직접 작성해 주세요.

| 이름 | 잘한 점 (Keep) | 아쉬운 점 (Problem) | 다음에 시도할 것 (Try) |
|---|---|---|---|
| 손민우 | 위험유형·안전 단계를 연결 테이블로 설계해 "진단 → 맞춤 FAQ 추천"을 DB에서 바로 조회하게 만들었다. CSV와 MySQL 결과(1,374건)를 자동으로 대조해 데이터 신뢰도를 숫자로 보여줄 수 있었다. | 프로젝트 이름과 산출물 정리가 마지막에 몰려 DB 이름(silverdrive) 등 초기 작업명이 남았다. | 이름·테이블 구조·화면 연결 방식 같은 공통 약속을 첫 주에 확정하고, 정합성 검사를 PR마다 자동 실행해 통합을 더 일찍 시작하겠다. |
| 윤지수 | 크롤링을 통해 필요한 FAQ 데이터를 직접 수집한 것은 물론 팀원의 부담을 덜기 위해 DB 구현에도 어느 정도 기여 | 젼공자임에도 초기 작업의 우선순위 선정 과정에서 혼동을 겪었고, 발표자료의 디자인과 내용 정리에 다소 어려움을 느낌 | AI를 좀 더 적극적으로 활용하여 전체적인 절차와 우선순위를 구체적으로 작성해 두되 AI의 도움을 받더라도 직접 적극적으로 실행에 옮길 것이며 다음 프로젝트 때는(못해도 최종 프로젝트에는) 유료 버전의 AI 사용도 고려 |
| 정환진 | 이번 프로젝트를 통해 GitHub, DB, ERD 등 앞으로 익혀야 할 기술과 부족한 부분을 확인했습니다. | GitHub 사용법과 DB 데이터 입력 및 ERD 작성 방법을 몰라 개발 과정에 적극적으로 참여하지 못했고, 팀원들에게 충분히 기여하지 못한 점이 아쉬웠습니다. | 더디더라도 기초부터 배우고 꾸준히 실습하여 다음 프로젝트에서는 맡은 역할을 책임감 있게 수행하고 팀에 기여하고 싶습니다. |
| 조현진 | 출처마다 상이한 행정구역 분류 기준을 통일하고, 지역 간 비교가 가능하도록 데이터를 전처리했다. 사용자 입장에서 데이터를 직관적으로 이해할 수 있도록 시각화 방식과 화면 구성을 지속적으로 개선했다. | 지역별 고령운전자 면허 소지자 수를 확보하는 데 한계가 있어, 실제 운전자 대비 사고 위험도를 정밀하게 분석하지 못했다. 자동차 고령 등록자 인구수를 65세 이상으로 구하지 못해서 아쉬웠습니다. | 조금 더 Github을 활용하는 프로젝트 경험. 실제 사용자를 대상으로 피드백을 받아 개발자의 관점에서 발견하기 어려운 사용성 문제를 개선하고자 한다.
| 조휘지 | 초기 아이디어 회의 참여 및 기능 소개 영상 제작을 통해 프로젝트를 이해하고자 노력함. | 기초 역량 부족과 결석으로 개발 과정에 함께하지 못하고 팀원들에게 충분한 도움이 되지 못한 점이 아쉬움.	 | 꾸준한 복습과 실습을 통해 부족한 역량을 보완하고, 다음 프로젝트에서는 맡은 역할을 책임감 있게 수행하며 적극적으로 참여하고자 함. |

<details>
<summary>프로젝트 진행 기록에서 정리한 기술 회고 (초안 — 팀 논의 후 수정)</summary>

- **기준 데이터는 한 곳에서** — 위험유형 · 단계 정의가 Python 상수와 SQL에 따로 있으면 어긋나기 쉬워,
  `constants.py`에서 SQL 시드를 생성하고 둘이 다르면 검증이 실패하도록 했습니다.
- **CSV 모드 = MySQL 모드** — DB가 없어도 같은 결과가 나오도록 pandas로 뷰와 같은 계산을 구현하고,
  두 결과를 1,374행 단위로 대조했습니다. 덕분에 DB 설치 전부터 화면을 만들 수 있었습니다.
- **반올림 전 값으로 판정** — 위험유형을 반올림한 지표로 판정하면 경계에 있는 지역이 바뀔 수 있어, 원값으로 비교했습니다.
- **원본 불변 · 재실행 안전** — 원본 폴더는 읽기 전용, 적재는 한 트랜잭션, 스키마는 `IF NOT EXISTS` + `--reset` 분리.
- **동적 사이트 수집** — 제조사 FAQ는 화면 구조가 바뀌면 바로 깨집니다(기아 하위 탭 개편). 선택자를 한곳에 모으고 실행 결과를 검사하는 습관이 필요했습니다.

</details>

---

## 데이터 출처

도로교통공단(시군구별 교통사고) · 행정안전부 / KOSIS(주민등록인구) · 국토교통부(자동차 등록현황) · 경찰청(운전면허 통계) ·
한국교통안전공단 · 자동차365 · 현대자동차 · 기아 FAQ. 자세한 파일 목록은 [`data/데이터_설명서.md`](data/데이터_설명서.md).

## 협업 규칙

- `main`에 직접 커밋 / 푸시하지 않습니다 — `feat/...` 브랜치 → Pull Request.
- `data/원본/`, `data/정제완료/`는 읽기 전용입니다. 새 수집 결과는 `data/raw/`에 저장합니다.
- 접속 정보는 `.env`에만 적습니다 (`.env`는 커밋되지 않음).
- DB 이름 `silverdrive`와 환경변수 `SILVERDRIVE_*`는 초기 작업명(SilverDrive Korea)을 그대로 씁니다. 바꾸면 기존 `.env`·DB와 연결이 끊어집니다.
