-- ============================================================================
-- SilverDrive Korea · MySQL 8.0+ 스키마 (10 tables) + 기준 데이터 시드
--   적재:  python -m common.load_mysql   (01_schema → 데이터 적재 → 02_view → 검산)
--   초기화: python -m common.load_mysql --reset   (sql/00_reset.sql 로 10개 테이블·뷰를 지운 뒤 다시 생성)
--   설계 원칙
--     1) 공간 해상도 2단계 분리: sido_master(17) ← sigungu_master(229)
--     2) 통계 ↔ FAQ 브릿지: risk_types(4) ← risk_stage_map(8) → faq_stages(5)
--     3) 허브 분석 뷰: v_district_safety (02_view.sql)
--   다시 실행해도 안전: 테이블은 IF NOT EXISTS, 시드는 ON DUPLICATE KEY UPDATE.
--     ※ IF NOT EXISTS 는 기존 테이블의 구조가 달라도 건너뛰므로, 적재기가 컬럼 구성을 따로 검사한다.
--   시드 값의 원본은 common/constants.py — 맨 아래 SEED 블록은 python -m common.seed_sql --write 로만 갱신.
-- ============================================================================
SET NAMES utf8mb4;

-- [DIM] 17개 광역시도 ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS sido_master (
    sido_code    CHAR(2)      NOT NULL COMMENT '도로교통공단 지역코드 앞 2자리 (region_code의 상위)',
    sido_name    VARCHAR(20)  NOT NULL,
    sido_short   VARCHAR(4)   NOT NULL COMMENT '화면 표시용 약칭 (서울, 경북 …)',
    sido_type    VARCHAR(10)  NOT NULL COMMENT '특별시/광역시/특별자치시/도/특별자치도',
    geo_prefix   CHAR(2)      NOT NULL COMMENT '2018 GeoJSON properties.code 앞 2자리',
    sort_order   TINYINT      NOT NULL,
    PRIMARY KEY (sido_code),
    UNIQUE KEY uk_sido_name (sido_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='17개 광역시도';

-- [DIM] 229개 표준 시군구 --------------------------------------------------------
CREATE TABLE IF NOT EXISTS sigungu_master (
    region_code   CHAR(4)      NOT NULL COMMENT '도로교통공단 표준 시군구 코드 (군위군=2235로 통일)',
    sido_code     CHAR(2)      NOT NULL,
    sigungu_name  VARCHAR(20)  NOT NULL,
    admin_unit    CHAR(1)      NOT NULL COMMENT '구/시/군',
    display_name  VARCHAR(30)  NOT NULL COMMENT '화면 표시명 (예: 서울 강남구)',
    geojson_key   VARCHAR(80)  NULL     COMMENT '원본 2018 GeoJSON code (일반구 통합 시 + 로 연결)',
    PRIMARY KEY (region_code),
    KEY ix_sigungu_sido (sido_code),
    CONSTRAINT fk_sigungu_sido FOREIGN KEY (sido_code) REFERENCES sido_master (sido_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='229개 표준 시군구';

-- [FACT] 시군구 연도별 65세+ 인구 · 등록차량 ------------------------------------
CREATE TABLE IF NOT EXISTS district_pop_vehicle (
    region_code     CHAR(4)   NOT NULL,
    year            SMALLINT  NOT NULL,
    pop65           INT       NOT NULL COMMENT '65세 이상 주민등록인구',
    total_vehicles  INT       NOT NULL COMMENT '전체 자동차 등록대수',
    PRIMARY KEY (region_code, year),
    CONSTRAINT fk_pv_region FOREIGN KEY (region_code) REFERENCES sigungu_master (region_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [FACT] 시군구 연도별 사고 (전체 + 고령운전) ------------------------------------
CREATE TABLE IF NOT EXISTS district_accidents (
    region_code        CHAR(4)   NOT NULL,
    year               SMALLINT  NOT NULL,
    all_accidents      INT       NOT NULL COMMENT '전체 교통사고 건수',
    elderly_accidents  INT       NOT NULL COMMENT '고령운전사고 건수',
    elderly_deaths     INT       NOT NULL COMMENT '고령운전사고 사망자수',
    elderly_injuries   INT       NOT NULL COMMENT '고령운전사고 부상자수',
    PRIMARY KEY (region_code, year),
    CONSTRAINT fk_acc_region FOREIGN KEY (region_code) REFERENCES sigungu_master (region_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [FACT] 시도 연도별 운전면허 소지자 ('전국' 행 제외) ----------------------------
CREATE TABLE IF NOT EXISTS sido_elderly_license (
    sido_code        CHAR(2)       NOT NULL,
    year             SMALLINT      NOT NULL,
    total_license    INT           NOT NULL,
    license65        INT           NOT NULL COMMENT '만 65세 이상',
    license75        INT           NOT NULL COMMENT '만 75세 이상',
    license65_ratio  DECIMAL(5,2)  NOT NULL COMMENT '65세+ / 전체 × 100',
    PRIMARY KEY (sido_code, year),
    CONSTRAINT fk_lic_sido FOREIGN KEY (sido_code) REFERENCES sido_master (sido_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [FACT] 시도 연도별 고령 차주 자동차 등록대수 ('전국' 행 제외) ------------------
CREATE TABLE IF NOT EXISTS sido_owner_age_reg (
    sido_code   CHAR(2)   NOT NULL,
    year        SMALLINT  NOT NULL,
    reg_60s     INT       NOT NULL,
    reg_70s     INT       NOT NULL,
    reg_80s     INT       NOT NULL,
    reg_90plus  INT       NOT NULL,
    PRIMARY KEY (sido_code, year),
    CONSTRAINT fk_own_sido FOREIGN KEY (sido_code) REFERENCES sido_master (sido_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [DIM] 4대 위험유형 (R1~R4) — 판정은 뷰가 하고, 이름·아이콘·색은 이 테이블이 가진다 --------
CREATE TABLE IF NOT EXISTS risk_types (
    risk_type_code  VARCHAR(12)   NOT NULL,
    risk_label      VARCHAR(20)   NOT NULL COMMENT '화면 표시명 (복합 고위험 …)',
    risk_axis       VARCHAR(30)   NOT NULL COMMENT '판정 축 설명 (사고 빈도↑ · 치사율↑)',
    risk_icon       VARCHAR(8)    NOT NULL,
    color_hex       CHAR(7)       NOT NULL,
    risk_summary    VARCHAR(200)  NOT NULL,
    sort_order      TINYINT       NOT NULL,
    PRIMARY KEY (risk_type_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='4대 위험유형';

-- [DIM] 5대 안전 대응 단계 --------------------------------------------------------
CREATE TABLE IF NOT EXISTS faq_stages (
    stage_code   CHAR(2)       NOT NULL,
    stage_name   VARCHAR(40)   NOT NULL,
    stage_short  VARCHAR(20)   NOT NULL,
    stage_icon   VARCHAR(8)    NOT NULL,
    stage_desc   VARCHAR(200)  NOT NULL,
    sort_order   TINYINT       NOT NULL,
    PRIMARY KEY (stage_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [BRIDGE] 위험유형(R1~R4) ↔ 추천 단계(S1~S5) ------------------------------------
CREATE TABLE IF NOT EXISTS risk_stage_map (
    risk_type_code      VARCHAR(12)  NOT NULL,
    stage_code          CHAR(2)      NOT NULL,
    recommend_priority  TINYINT      NOT NULL,
    PRIMARY KEY (risk_type_code, stage_code),
    UNIQUE KEY uk_risk_priority (risk_type_code, recommend_priority),
    KEY ix_rsm_stage (stage_code),
    CONSTRAINT fk_rsm_risk  FOREIGN KEY (risk_type_code) REFERENCES risk_types (risk_type_code),
    CONSTRAINT fk_rsm_stage FOREIGN KEY (stage_code)     REFERENCES faq_stages (stage_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [FACT] 통합 마스킹 FAQ ----------------------------------------------------------
CREATE TABLE IF NOT EXISTS faq_items (
    faq_id          VARCHAR(10)   NOT NULL,
    orig_faq_id     VARCHAR(40)   NOT NULL,
    company         VARCHAR(30)   NOT NULL,
    crawl_type      VARCHAR(10)   NOT NULL COMMENT 'BS4(공공) / Selenium(제조사)',
    stage_code      CHAR(2)       NOT NULL,
    category        VARCHAR(40)   NOT NULL,
    tags            VARCHAR(100)  NOT NULL DEFAULT '',
    question        VARCHAR(500)  NOT NULL,
    answer_masked   TEXT          NOT NULL,
    source_url      VARCHAR(500)  NOT NULL,
    collected_at    DATETIME      NULL,
    is_core         TINYINT(1)    NOT NULL DEFAULT 1 COMMENT '고령운전 핵심 Q&A 여부 (0 = 행정·시스템 문의)',
    priority_score  SMALLINT      NOT NULL DEFAULT 0 COMMENT '맞춤 추천 정렬 가중치',
    PRIMARY KEY (faq_id),
    KEY ix_faq_stage (stage_code, is_core, priority_score),
    FULLTEXT KEY ft_faq_text (question, answer_masked) WITH PARSER ngram,
    CONSTRAINT fk_faq_stage FOREIGN KEY (stage_code) REFERENCES faq_stages (stage_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- >>> SEED BEGIN (python -m common.seed_sql --write 로 생성 · 직접 고치지 말 것)

INSERT INTO sido_master (sido_code, sido_name, sido_short, sido_type, geo_prefix, sort_order) VALUES
    ('11', '서울특별시', '서울', '특별시', '11', 1),
    ('12', '부산광역시', '부산', '광역시', '21', 2),
    ('22', '대구광역시', '대구', '광역시', '22', 3),
    ('23', '인천광역시', '인천', '광역시', '23', 4),
    ('24', '광주광역시', '광주', '광역시', '24', 5),
    ('25', '대전광역시', '대전', '광역시', '25', 6),
    ('26', '울산광역시', '울산', '광역시', '26', 7),
    ('27', '세종특별자치시', '세종', '특별자치시', '29', 8),
    ('13', '경기도', '경기', '도', '31', 9),
    ('14', '강원특별자치도', '강원', '특별자치도', '32', 10),
    ('15', '충청북도', '충북', '도', '33', 11),
    ('16', '충청남도', '충남', '도', '34', 12),
    ('17', '전북특별자치도', '전북', '특별자치도', '35', 13),
    ('18', '전라남도', '전남', '도', '36', 14),
    ('19', '경상북도', '경북', '도', '37', 15),
    ('20', '경상남도', '경남', '도', '38', 16),
    ('21', '제주특별자치도', '제주', '특별자치도', '39', 17)
AS new
ON DUPLICATE KEY UPDATE sido_name = new.sido_name, sido_short = new.sido_short, sido_type = new.sido_type, geo_prefix = new.geo_prefix, sort_order = new.sort_order;

INSERT INTO risk_types (risk_type_code, risk_label, risk_axis, risk_icon, color_hex, risk_summary, sort_order) VALUES
    ('R1_COMPLEX', '복합 고위험', '사고 빈도↑ · 치사율↑', '⛔', '#B42841', '사고도 잦고, 사고가 나면 목숨을 잃는 비율도 전국 평균보다 높습니다.', 1),
    ('R2_FATAL', '치명사고 주의', '사고 빈도↓ · 치사율↑', '⚠️', '#E8A030', '사고 건수는 평균보다 적지만, 한 번 사고가 나면 치명적인 경우가 많습니다.', 2),
    ('R3_FREQ', '도심 다발형', '사고 빈도↑ · 치사율↓', '🚦', '#4A5FA8', '사고는 자주 일어나지만, 대부분 사망까지 이어지지 않는 접촉사고 형태입니다.', 3),
    ('R4_STABLE', '상대 안정형', '사고 빈도↓ · 치사율↓', '✅', '#3AA68F', '사고 빈도와 치사율이 모두 전국 평균보다 낮은 편입니다.', 4)
AS new
ON DUPLICATE KEY UPDATE risk_label = new.risk_label, risk_axis = new.risk_axis, risk_icon = new.risk_icon, color_hex = new.color_hex, risk_summary = new.risk_summary, sort_order = new.sort_order;

INSERT INTO faq_stages (stage_code, stage_name, stage_short, stage_icon, stage_desc, sort_order) VALUES
    ('S1', '고령면허 갱신·적성·치매검사', '면허·적성검사', '🪪', '만 65·75세 이상 적성검사 주기, 치매선별검사, 고령운전자 교통안전교육, 면허증 사진', 1),
    ('S2', '긴급대처·경고등·안전운전', '긴급·경고등', '🚨', '긴급출동·견인, 계기판 경고등, 에어백, 빙판길 등 돌발상황 대처와 도로안전 제도', 2),
    ('S3', '주행보조(ADAS)·내비·블랙박스', 'ADAS·내비·블랙박스', '🧭', '내비게이션, 빌트인캠(블랙박스), 커넥티드 서비스 등 운전을 돕는 기능', 3),
    ('S4', '정기검사·타이어·차량정비', '정기검사·정비', '🔧', '자동차 정기·종합검사와 과태료, 타이어·배터리·소모품 정비, 리콜', 4),
    ('S5', '면허 자진반납·차량 폐차/이전', '자진반납·폐차', '🤝', '운전면허 자진반납 혜택·절차, 차량 폐차·말소·명의이전 등 운전 정리', 5)
AS new
ON DUPLICATE KEY UPDATE stage_name = new.stage_name, stage_short = new.stage_short, stage_icon = new.stage_icon, stage_desc = new.stage_desc, sort_order = new.sort_order;

INSERT INTO risk_stage_map (risk_type_code, stage_code, recommend_priority) VALUES
    ('R1_COMPLEX', 'S1', 1),
    ('R1_COMPLEX', 'S5', 2),
    ('R2_FATAL', 'S2', 1),
    ('R2_FATAL', 'S1', 2),
    ('R3_FREQ', 'S3', 1),
    ('R3_FREQ', 'S4', 2),
    ('R4_STABLE', 'S4', 1),
    ('R4_STABLE', 'S1', 2)
AS new
ON DUPLICATE KEY UPDATE recommend_priority = new.recommend_priority;

-- <<< SEED END
