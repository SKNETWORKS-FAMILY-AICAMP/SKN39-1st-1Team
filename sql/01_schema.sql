-- ============================================================================
-- SilverDrive Korea · MySQL 8.0 스키마 (9 tables)
--   적재:  python -m common.load_mysql   (01_schema → 데이터 적재 → 02_view → 검산)
--   설계 원칙
--     1) 공간 해상도 2단계 분리: sido_master(17) ← sigungu_master(229)
--     2) 통계 ↔ FAQ 브릿지: risk_stage_map (R1~R4 ↔ S1~S5)
--     3) 허브 분석 뷰: v_district_safety (02_view.sql)
-- ============================================================================
SET NAMES utf8mb4;

DROP VIEW  IF EXISTS v_district_safety;
DROP TABLE IF EXISTS faq_items;
DROP TABLE IF EXISTS risk_stage_map;
DROP TABLE IF EXISTS faq_stages;
DROP TABLE IF EXISTS sido_owner_age_reg;
DROP TABLE IF EXISTS sido_elderly_license;
DROP TABLE IF EXISTS district_accidents;
DROP TABLE IF EXISTS district_pop_vehicle;
DROP TABLE IF EXISTS sigungu_master;
DROP TABLE IF EXISTS sido_master;

-- [DIM] 17개 광역시도 ----------------------------------------------------------
CREATE TABLE sido_master (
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
CREATE TABLE sigungu_master (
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
CREATE TABLE district_pop_vehicle (
    region_code     CHAR(4)   NOT NULL,
    year            SMALLINT  NOT NULL,
    pop65           INT       NOT NULL COMMENT '65세 이상 주민등록인구',
    total_vehicles  INT       NOT NULL COMMENT '전체 자동차 등록대수',
    PRIMARY KEY (region_code, year),
    CONSTRAINT fk_pv_region FOREIGN KEY (region_code) REFERENCES sigungu_master (region_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [FACT] 시군구 연도별 사고 (전체 + 고령운전) ------------------------------------
CREATE TABLE district_accidents (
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
CREATE TABLE sido_elderly_license (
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
CREATE TABLE sido_owner_age_reg (
    sido_code   CHAR(2)   NOT NULL,
    year        SMALLINT  NOT NULL,
    reg_60s     INT       NOT NULL,
    reg_70s     INT       NOT NULL,
    reg_80s     INT       NOT NULL,
    reg_90plus  INT       NOT NULL,
    PRIMARY KEY (sido_code, year),
    CONSTRAINT fk_own_sido FOREIGN KEY (sido_code) REFERENCES sido_master (sido_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [DIM] 5대 안전 대응 단계 --------------------------------------------------------
CREATE TABLE faq_stages (
    stage_code   CHAR(2)       NOT NULL,
    stage_name   VARCHAR(40)   NOT NULL,
    stage_short  VARCHAR(20)   NOT NULL,
    stage_icon   VARCHAR(8)    NOT NULL,
    stage_desc   VARCHAR(200)  NOT NULL,
    sort_order   TINYINT       NOT NULL,
    PRIMARY KEY (stage_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [BRIDGE] 위험유형(R1~R4) ↔ 추천 단계(S1~S5) ------------------------------------
CREATE TABLE risk_stage_map (
    risk_type_code      VARCHAR(12)  NOT NULL,
    stage_code          CHAR(2)      NOT NULL,
    recommend_priority  TINYINT      NOT NULL,
    PRIMARY KEY (risk_type_code, stage_code),
    UNIQUE KEY uk_risk_priority (risk_type_code, recommend_priority),
    CONSTRAINT fk_rsm_stage FOREIGN KEY (stage_code) REFERENCES faq_stages (stage_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- [FACT] 통합 마스킹 FAQ ----------------------------------------------------------
CREATE TABLE faq_items (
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
