-- ============================================================================
-- 앱이 MySQL 모드에서 실제로 실행하는 쿼리 (core/repository.py가 "-- name:" 단위로 읽음)
-- 파라미터는 PyMySQL 형식 %(name)s
-- ============================================================================

-- name: district_safety
SELECT * FROM v_district_safety ORDER BY year, region_code;

-- name: view_row_count
SELECT COUNT(*) AS n, COUNT(DISTINCT region_code) AS regions, COUNT(DISTINCT year) AS years FROM v_district_safety;

-- name: recommend_faq
-- 지역 클릭 → 위험유형 → 1·2순위 대응단계 → 단계별 상위 FAQ (ROW_NUMBER 윈도우 함수)
WITH target AS (
    SELECT risk_type_code
    FROM v_district_safety
    WHERE region_code = %(region_code)s AND year = %(year)s
),
ranked AS (
    SELECT
        r.risk_type_code, r.recommend_priority,
        s.stage_code, s.stage_name, s.stage_icon,
        f.faq_id, f.orig_faq_id, f.company, f.crawl_type, f.category, f.tags,
        f.question, f.answer_masked, f.source_url, f.collected_at, f.is_core, f.priority_score,
        ROW_NUMBER() OVER (PARTITION BY r.recommend_priority
                           ORDER BY f.priority_score DESC, f.faq_id) AS rn
    FROM target t
    JOIN risk_stage_map r ON r.risk_type_code = t.risk_type_code
    JOIN faq_stages s     ON s.stage_code     = r.stage_code
    JOIN faq_items f      ON f.stage_code     = r.stage_code AND f.is_core = 1
)
SELECT *
FROM ranked
WHERE (recommend_priority = 1 AND rn <= %(n1)s)
   OR (recommend_priority = 2 AND rn <= %(n2)s)
ORDER BY recommend_priority, rn;

-- name: lagged_change
-- 시작~종료 연도 변화량: LAG(x, 종료-시작) OVER (PARTITION BY region_code ORDER BY year)
WITH lagged AS (
    SELECT
        v.*,
        LAG(v.acc_per_1k_pop65,  %(gap)s) OVER w AS prev_acc_per_1k,
        LAG(v.fatality_rate,     %(gap)s) OVER w AS prev_fatality,
        LAG(v.elderly_accidents, %(gap)s) OVER w AS prev_accidents,
        LAG(v.risk_type_code,    %(gap)s) OVER w AS prev_risk
    FROM v_district_safety v
    WINDOW w AS (PARTITION BY v.region_code ORDER BY v.year)
)
SELECT
    lagged.*,
    acc_per_1k_pop65 - prev_acc_per_1k AS delta_acc_per_1k,
    fatality_rate    - prev_fatality   AS delta_fatality
FROM lagged
WHERE year = %(end)s AND prev_accidents IS NOT NULL;

-- name: national_by_year
-- Hero KPI: 시군구 합계 + 17개 시도 면허 합계 ('전국' 행은 테이블에 없으므로 2배 집계 없음)
SELECT
    v.year,
    SUM(v.pop65)             AS pop65,
    SUM(v.elderly_accidents) AS elderly_accidents,
    SUM(v.elderly_deaths)    AS elderly_deaths,
    MAX(v.nat_fatality_rate) AS fatality_rate,
    MAX(l.license65)         AS license65,
    MAX(l.license75)         AS license75
FROM v_district_safety v
JOIN (SELECT year, SUM(license65) AS license65, SUM(license75) AS license75
      FROM sido_elderly_license GROUP BY year) l ON l.year = v.year
GROUP BY v.year
ORDER BY v.year;
