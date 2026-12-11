CREATE OR REPLACE VIEW v_district_safety AS
WITH base AS (
    SELECT
        dpv.year,
        sg.region_code,
        sm.sido_code,
        sm.sido_name,
        sm.sido_short,
        sg.sigungu_name,
        sg.admin_unit,
        sg.display_name,
        sg.geojson_key,
        dpv.pop65,
        dpv.total_vehicles,
        da.all_accidents,
        da.elderly_accidents,
        da.elderly_deaths,
        da.elderly_injuries,
        COALESCE(ROUND(da.elderly_accidents * 1000.0  / NULLIF(dpv.pop65, 0), 3), 0)             AS acc_per_1k_pop65,
        COALESCE(ROUND(da.elderly_accidents * 10000.0 / NULLIF(dpv.total_vehicles, 0), 2), 0)    AS acc_per_10k_veh,
        COALESCE(ROUND(da.elderly_deaths    * 100.0   / NULLIF(da.elderly_accidents, 0), 2), 0)  AS fatality_rate,
        COALESCE(ROUND(da.elderly_accidents * 100.0   / NULLIF(da.all_accidents, 0), 2), 0)      AS elderly_acc_share
    FROM district_pop_vehicle dpv
    JOIN district_accidents da ON dpv.year = da.year AND dpv.region_code = da.region_code
    JOIN sigungu_master sg     ON dpv.region_code = sg.region_code
    JOIN sido_master sm        ON sg.sido_code = sm.sido_code
),
nat_avg AS (
    SELECT
        year,
        SUM(elderly_accidents) * 1000.0 / NULLIF(SUM(pop65), 0)            AS nat_acc_per_1k,
        SUM(elderly_deaths)    * 100.0  / NULLIF(SUM(elderly_accidents), 0) AS nat_fatality_rate
    FROM base
    GROUP BY year
)
SELECT
    b.*,
    ROUND(n.nat_acc_per_1k, 3)    AS nat_acc_per_1k_pop65,
    ROUND(n.nat_fatality_rate, 2) AS nat_fatality_rate,
    rt.risk_type_code,
    rt.risk_label,
    rt.risk_axis,
    rt.risk_icon,
    rt.color_hex,
    rt.risk_summary
FROM base b
JOIN nat_avg n ON b.year = n.year
JOIN risk_types rt
  ON rt.risk_type_code = CASE
      WHEN b.acc_per_1k_pop65 >= n.nat_acc_per_1k AND b.fatality_rate >= n.nat_fatality_rate THEN 'R1_COMPLEX'
      WHEN b.acc_per_1k_pop65 <  n.nat_acc_per_1k AND b.fatality_rate >= n.nat_fatality_rate THEN 'R2_FATAL'
      WHEN b.acc_per_1k_pop65 >= n.nat_acc_per_1k AND b.fatality_rate <  n.nat_fatality_rate THEN 'R3_FREQ'
      ELSE 'R4_STABLE'
  END;
