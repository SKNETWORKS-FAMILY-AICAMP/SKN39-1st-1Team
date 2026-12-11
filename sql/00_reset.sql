-- ============================================================================
-- 00_reset.sql — SilverDrive 테이블 10개와 뷰를 지운다 (python -m common.load_mysql --reset 일 때만 실행)
--   구조를 바꿨는데 IF NOT EXISTS 때문에 반영이 안 될 때 쓴다. 데이터가 모두 사라지므로 기본 실행에서는 쓰지 않는다.
--   FK 역순으로 지운다.
-- ============================================================================
DROP VIEW  IF EXISTS v_district_safety;
DROP TABLE IF EXISTS faq_items;
DROP TABLE IF EXISTS risk_stage_map;
DROP TABLE IF EXISTS faq_stages;
DROP TABLE IF EXISTS risk_types;
DROP TABLE IF EXISTS sido_owner_age_reg;
DROP TABLE IF EXISTS sido_elderly_license;
DROP TABLE IF EXISTS district_accidents;
DROP TABLE IF EXISTS district_pop_vehicle;
DROP TABLE IF EXISTS sigungu_master;
DROP TABLE IF EXISTS sido_master;
