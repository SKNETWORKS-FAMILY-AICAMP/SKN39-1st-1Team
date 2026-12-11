-- =========================================================
-- 01_schema.sql (현재 선택된 DB에 바로 생성 · 권한오류 없음)
-- =========================================================

-- 1. 기준(마스터) 테이블
CREATE TABLE IF NOT EXISTS sido_master (
    sido_code   CHAR(2)     PRIMARY KEY,
    sido_name   VARCHAR(20) NOT NULL UNIQUE,
    sido_short  VARCHAR(4)  NOT NULL,
    sido_type   VARCHAR(10) NOT NULL,
    geo_prefix  CHAR(2)     NOT NULL,
    sort_order  TINYINT     NOT NULL
);

CREATE TABLE IF NOT EXISTS sigungu_master (
    region_code  CHAR(4)     PRIMARY KEY,
    sido_code    CHAR(2)     NOT NULL,
    sigungu_name VARCHAR(20) NOT NULL,
    admin_unit   CHAR(1)     NOT NULL,
    display_name VARCHAR(30) NOT NULL,
    geojson_key  VARCHAR(80) NOT NULL UNIQUE,
    CONSTRAINT fk_sigungu_sido FOREIGN KEY (sido_code) REFERENCES sido_master(sido_code)
);

CREATE TABLE IF NOT EXISTS risk_types (
    risk_type_code VARCHAR(12)  PRIMARY KEY,
    risk_label     VARCHAR(20)  NOT NULL,
    risk_axis      VARCHAR(30)  NOT NULL,
    risk_icon      VARCHAR(8)   NOT NULL,
    color_hex      CHAR(7)      NOT NULL,
    risk_summary   VARCHAR(200) NOT NULL,
    sort_order     TINYINT      NOT NULL
);

CREATE TABLE IF NOT EXISTS faq_stages (
    stage_code  CHAR(2)      PRIMARY KEY,
    stage_name  VARCHAR(40)  NOT NULL,
    stage_short VARCHAR(20)  NOT NULL,
    stage_icon  VARCHAR(8)   NOT NULL,
    stage_desc  VARCHAR(200) NOT NULL,
    sort_order  TINYINT      NOT NULL
);

-- 2. 연결 테이블
CREATE TABLE IF NOT EXISTS risk_stage_map (
    risk_type_code     VARCHAR(12) NOT NULL,
    stage_code         CHAR(2)     NOT NULL,
    recommend_priority TINYINT     NOT NULL,
    PRIMARY KEY (risk_type_code, stage_code),
    CONSTRAINT fk_rsm_risk  FOREIGN KEY (risk_type_code) REFERENCES risk_types(risk_type_code),
    CONSTRAINT fk_rsm_stage FOREIGN KEY (stage_code)     REFERENCES faq_stages(stage_code)
);

-- 3. 연도별 통계 & FAQ 테이블 (district_pop_vehicle 포함)
CREATE TABLE IF NOT EXISTS sido_elderly_license (
    year            SMALLINT     NOT NULL,
    sido_code       CHAR(2)      NOT NULL,
    total_license   INT          NOT NULL,
    license65       INT          NOT NULL,
    license75       INT          NOT NULL,
    license65_ratio DECIMAL(5,2) NOT NULL,
    PRIMARY KEY (year, sido_code),
    CONSTRAINT fk_sel_sido FOREIGN KEY (sido_code) REFERENCES sido_master(sido_code)
);

CREATE TABLE IF NOT EXISTS sido_owner_age_reg (
    year       SMALLINT NOT NULL,
    sido_code  CHAR(2)  NOT NULL,
    reg_60s    INT      NOT NULL,
    reg_70s    INT      NOT NULL,
    reg_80s    INT      NOT NULL,
    reg_90plus INT      NOT NULL,
    PRIMARY KEY (year, sido_code),
    CONSTRAINT fk_soar_sido FOREIGN KEY (sido_code) REFERENCES sido_master(sido_code)
);

CREATE TABLE IF NOT EXISTS district_pop_vehicle (
    year           SMALLINT NOT NULL,
    region_code    CHAR(4)  NOT NULL,
    pop65          INT      NOT NULL,
    total_vehicles INT      NOT NULL,
    PRIMARY KEY (year, region_code),
    CONSTRAINT fk_dpv_region FOREIGN KEY (region_code) REFERENCES sigungu_master(region_code)
);

CREATE TABLE IF NOT EXISTS district_accidents (
    year              SMALLINT NOT NULL,
    region_code       CHAR(4)  NOT NULL,
    all_accidents     INT      NOT NULL DEFAULT 0,
    elderly_accidents INT      NOT NULL DEFAULT 0,
    elderly_deaths    INT      NOT NULL DEFAULT 0,
    elderly_injuries  INT      NOT NULL DEFAULT 0,
    PRIMARY KEY (year, region_code),
    CONSTRAINT fk_da_region FOREIGN KEY (region_code) REFERENCES sigungu_master(region_code)
);

CREATE TABLE IF NOT EXISTS faq_items (
    faq_id         VARCHAR(10)  PRIMARY KEY,
    orig_faq_id    VARCHAR(40)  NOT NULL,
    company        VARCHAR(30)  NOT NULL,
    crawl_type     VARCHAR(10)  NOT NULL,
    stage_code     CHAR(2)      NOT NULL,
    category       VARCHAR(40)  NOT NULL,
    tags           VARCHAR(100) NULL,
    question       VARCHAR(500) NOT NULL,
    answer_masked  TEXT         NOT NULL,
    source_url     VARCHAR(500) NOT NULL,
    collected_at   DATETIME     NOT NULL,
    is_core        TINYINT(1)   NOT NULL DEFAULT 0,
    priority_score SMALLINT     NOT NULL DEFAULT 50,
    CONSTRAINT fk_faq_stage FOREIGN KEY (stage_code) REFERENCES faq_stages(stage_code),
    INDEX idx_faq_stage_score (stage_code, is_core DESC, priority_score DESC)
);

-- 4. 기준 데이터 시드
INSERT INTO sido_master (sido_code, sido_name, sido_short, sido_type, geo_prefix, sort_order) VALUES
('11', '서울특별시',     '서울', '특별시',     '11', 1),
('12', '부산광역시',     '부산', '광역시',     '21', 2),
('22', '대구광역시',     '대구', '광역시',     '22', 3),
('23', '인천광역시',     '인천', '광역시',     '23', 4),
('24', '광주광역시',     '광주', '광역시',     '24', 5),
('25', '대전광역시',     '대전', '광역시',     '25', 6),
('26', '울산광역시',     '울산', '광역시',     '26', 7),
('27', '세종특별자치시', '세종', '특별자치시', '29', 8),
('13', '경기도',         '경기', '도',         '31', 9),
('14', '강원특별자치도', '강원', '특별자치도', '32', 10),
('15', '충청북도',       '충북', '도',         '33', 11),
('16', '충청남도',       '충남', '도',         '34', 12),
('17', '전북특별자치도', '전북', '특별자치도', '35', 13),
('18', '전라남도',       '전남', '도',         '36', 14),
('19', '경상북도',       '경북', '도',         '37', 15),
('20', '경상남도',       '경남', '도',         '38', 16),
('21', '제주특별자치도', '제주', '특별자치도', '39', 17)
ON DUPLICATE KEY UPDATE sido_name = VALUES(sido_name);

INSERT INTO risk_types (risk_type_code, risk_label, risk_axis, risk_icon, color_hex, risk_summary, sort_order) VALUES
('R1_COMPLEX', '복합 고위험',   '사고 빈도 ↑ · 치사율 ↑', '🚨', '#EF4444', '고령자 사고 빈도와 치사율이 모두 전국 평균보다 높은 최우선 관리 지역', 1),
('R2_FATAL',   '치명사고 주의', '사고 빈도 ↓ · 치사율 ↑', '⚠️', '#F59E0B', '사고 건수는 낮으나 발생 시 사망으로 이어질 위험이 높은 지역', 2),
('R3_FREQ',    '도심 다발형',   '사고 빈도 ↑ · 치사율 ↓', '🚗', '#3B82F6', '교통량이 많아 경미·접촉 등 고령운전 사고 빈도가 높은 지역', 3),
('R4_STABLE',  '상대 안정형',   '사고 빈도 ↓ · 치사율 ↓', '🛡️', '#10B981', '사고 빈도와 치사율이 모두 전국 평균 이하인 상대적 안정 지역', 4)
ON DUPLICATE KEY UPDATE risk_label = VALUES(risk_label);

INSERT INTO faq_stages (stage_code, stage_name, stage_short, stage_icon, stage_desc, sort_order) VALUES
('S1', '면허·적성·치매검사', '적성·치매',   '🪪', '만 65세/75세 이상 정기 적성검사, 의무교육 및 치매선별검사 안내', 1),
('S2', '긴급대처·경고등',    '긴급·경고등', '🚨', '주행 중 시동 꺼짐, 계기판 경고등, 에어백 및 비상상황 대응', 2),
('S3', 'ADAS·내비·블랙박스', 'ADAS·보조',  '🛰️', '충돌방지 보조, 전자식 파킹브레이크(EPB), 내비·빌트인캠 활용', 3),
('S4', '정기검사·정비',      '정기검사',    '🔧', '자동차 정기·종합검사 주기, 과태료, 감면 및 일상 정비 안내', 4),
('S5', '자진반납·폐차',      '반납·폐차',   '🤝', '고령운전자 운전면허 자진반납 절차, 인센티브 및 차량 말소·폐차', 5)
ON DUPLICATE KEY UPDATE stage_name = VALUES(stage_name);

INSERT INTO risk_stage_map (risk_type_code, stage_code, recommend_priority) VALUES
('R1_COMPLEX', 'S1', 1), ('R1_COMPLEX', 'S5', 2),
('R2_FATAL',   'S2', 1), ('R2_FATAL',   'S1', 2),
('R3_FREQ',    'S3', 1), ('R3_FREQ',    'S4', 2),
('R4_STABLE',  'S4', 1), ('R4_STABLE',  'S1', 2)
ON DUPLICATE KEY UPDATE recommend_priority = VALUES(recommend_priority);

-- 생성 확인
SHOW TABLES;