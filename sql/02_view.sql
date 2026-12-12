-- ============================================================================
-- v_district_safety : 4개 통계/마스터 테이블 JOIN + 4대 표준지표 + 위험유형 자동 판정 + 유형 이름(risk_types)
--   · 0 나누기 방지: NULLIF
--   · 곱셈을 먼저 하고 .0 리터럴을 써서 DECIMAL 정밀도 손실 방지
--     (a / b * 1000 은 a/b 가 소수 4자리로 잘린 뒤 곱해져 8.946 → 8.900 이 된다)
--   · 위험유형은 반올림 전 값으로, 같은 연도의 전국 평균(가중 평균)과 비교
--   · 판정은 이 뷰가 하고(CASE), 이름·아이콘은 risk_types 에서 가져온다.
--     LEFT JOIN 이라 risk_types 에 행이 빠져도 시군구 행이 사라지지 않는다 (적재기가 이름 누락을 따로 검사).
-- ============================================================================
CREATE OR REPLACE VIEW v_district_safety AS
WITH base AS (
    SELECT
        m.region_code, m.sido_code, s.sido_name, s.sido_short, s.sido_type,
        m.sigungu_name, m.admin_unit, m.display_name,
        p.year, p.pop65, p.total_vehicles,
        a.all_accidents, a.elderly_accidents, a.elderly_deaths, a.elderly_injuries,
        a.elderly_accidents * 1000.0  / NULLIF(p.pop65, 0)             AS r_acc_1k,
        a.elderly_accidents * 10000.0 / NULLIF(p.total_vehicles, 0)    AS r_acc_10k,
        a.elderly_deaths    * 100.0   / NULLIF(a.elderly_accidents, 0) AS r_fatal,
        a.elderly_accidents * 100.0   / NULLIF(a.all_accidents, 0)     AS r_share
    FROM sigungu_master m
    JOIN sido_master s          ON s.sido_code   = m.sido_code
    JOIN district_pop_vehicle p ON p.region_code = m.region_code
    JOIN district_accidents a   ON a.region_code = p.region_code AND a.year = p.year
),
nat AS (
    SELECT
        year,
        SUM(elderly_accidents) * 1000.0 / NULLIF(SUM(pop65), 0)          AS nat_acc_1k,
        SUM(elderly_deaths)    * 100.0  / NULLIF(SUM(elderly_accidents), 0) AS nat_fatal
    FROM base
    GROUP BY year
),
judged AS (
    SELECT
        b.region_code, b.sido_code, b.sido_name, b.sido_short, b.sido_type,
        b.sigungu_name, b.admin_unit, b.display_name,
        b.year, b.pop65, b.total_vehicles,
        b.all_accidents, b.elderly_accidents, b.elderly_deaths, b.elderly_injuries,
        ROUND(b.r_acc_1k, 3)   AS acc_per_1k_pop65,
        ROUND(b.r_acc_10k, 3)  AS acc_per_10k_cars,
        ROUND(b.r_fatal, 2)    AS fatality_rate,
        ROUND(b.r_share, 2)    AS elderly_acc_share,
        ROUND(n.nat_acc_1k, 3) AS nat_acc_per_1k_pop65,
        ROUND(n.nat_fatal, 2)  AS nat_fatality_rate,
        CASE
            WHEN b.r_acc_1k >= n.nat_acc_1k AND COALESCE(b.r_fatal, 0) >= n.nat_fatal THEN 'R1_COMPLEX'
            WHEN b.r_acc_1k <  n.nat_acc_1k AND COALESCE(b.r_fatal, 0) >= n.nat_fatal THEN 'R2_FATAL'
            WHEN b.r_acc_1k >= n.nat_acc_1k                                          THEN 'R3_FREQ'
            ELSE 'R4_STABLE'
        END AS risk_type_code
    FROM base b
    JOIN nat n ON n.year = b.year
)
SELECT
    j.*,
    rt.risk_label,
    rt.risk_icon
FROM judged j
LEFT JOIN risk_types rt ON rt.risk_type_code = j.risk_type_code;
