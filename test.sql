-- ① 단계별(S1~S5) FAQ 몇 건씩 들어갔는지 확인
SELECT stage_code, COUNT(*) AS cnt FROM faq_items GROUP BY stage_code ORDER BY stage_code;

-- ② 뷰 조회 확인 (2025년 상위 5개 지역)
SELECT display_name, acc_per_1k_pop65, fatality_rate, risk_type_code
FROM v_district_safety
WHERE year = 2025
ORDER BY acc_per_1k_pop65 DESC
LIMIT 5;