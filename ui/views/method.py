"""데이터·방법론 — 정합성 자동 검증 결과, 계산식, 위험유형 규칙, DB 구조, 명세서와 다른 점."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import store
from ui import components as ui
from common.constants import RISK_STAGE_MAP, RISK_TYPES, STAGES

ER_DOT = """
digraph G {
  graph [rankdir=LR, bgcolor="transparent", fontname="Malgun Gothic", pad=0.2, nodesep=0.35, ranksep=0.7];
  node  [shape=plaintext, fontname="Malgun Gothic", fontsize=10];
  edge  [color="#8A94A3", arrowsize=0.7];
  sido [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#1F3A5F"><font color="white"><b>sido_master</b> (17)</font></td></tr>
    <tr><td align="left"><b>PK</b> sido_code · sido_name · sido_type</td></tr></table>>];
  sgg [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#1F3A5F"><font color="white"><b>sigungu_master</b> (229)</font></td></tr>
    <tr><td align="left"><b>PK</b> region_code · sido_code(FK) · geojson_key</td></tr></table>>];
  pop [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#2B4C78"><font color="white"><b>district_pop_vehicle</b> (1,374)</font></td></tr>
    <tr><td align="left"><b>PK</b> region_code + year · pop65 · total_vehicles</td></tr></table>>];
  acc [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#2B4C78"><font color="white"><b>district_accidents</b> (1,374)</font></td></tr>
    <tr><td align="left"><b>PK</b> region_code + year · all/elderly accidents · deaths · injuries</td></tr></table>>];
  lic [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#2B4C78"><font color="white"><b>sido_elderly_license</b> (102)</font></td></tr>
    <tr><td align="left"><b>PK</b> sido_code + year · license65 · license75</td></tr></table>>];
  own [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#2B4C78"><font color="white"><b>sido_owner_age_reg</b> (102)</font></td></tr>
    <tr><td align="left"><b>PK</b> sido_code + year · 60대~90세+ 등록대수</td></tr></table>>];
  view [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="#FDF3E1" color="#E8A030">
    <tr><td bgcolor="#E8A030"><b>VIEW v_district_safety</b> (1,374)</td></tr>
    <tr><td align="left">4대 지표 · 전국 평균 · risk_type_code (R1~R4) · risk_label</td></tr></table>>];
  rt [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#12715F"><font color="white"><b>risk_types</b> (4)</font></td></tr>
    <tr><td align="left"><b>PK</b> risk_type_code (R1~R4) · 이름 · 아이콘 · 색</td></tr></table>>];
  rsm [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#12715F"><font color="white"><b>risk_stage_map</b> (8)</font></td></tr>
    <tr><td align="left"><b>PK</b> risk_type_code + stage_code · priority</td></tr></table>>];
  stg [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#12715F"><font color="white"><b>faq_stages</b> (5)</font></td></tr>
    <tr><td align="left"><b>PK</b> stage_code (S1~S5)</td></tr></table>>];
  faq [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" bgcolor="white" color="#C5CCD5">
    <tr><td bgcolor="#12715F"><font color="white"><b>faq_items</b> (245)</font></td></tr>
    <tr><td align="left"><b>PK</b> faq_id · stage_code(FK) · answer_masked · FULLTEXT</td></tr></table>>];
  sido -> sgg; sgg -> pop; sgg -> acc; sido -> lic; sido -> own;
  pop -> view [style=dashed, label=" JOIN", fontsize=9, fontcolor="#5B6B7F"];
  acc -> view [style=dashed]; sgg -> view [style=dashed];
  view -> rsm [style=dashed, label=" risk_type_code", fontsize=9, fontcolor="#5B6B7F"];
  rt -> rsm; stg -> rsm; stg -> faq;
  rt -> view [style=dashed, label=" LEFT JOIN 이름", fontsize=9, fontcolor="#5B6B7F"];
}
"""


def render() -> None:
    ui.hero("데이터 · 방법론",
            "모든 숫자가 어디서 왔고 어떻게 계산됐는지, 그리고 앱이 실행될 때마다 자동으로 확인하는 정합성 검사 결과입니다.",
            eyebrow="투명성", icon="manage_search")
    info = store.source_info()
    rep = store.integrity_report()
    checks = pd.DataFrame(rep["checks"])
    n_ok = int(checks["ok"].sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("데이터 소스", info["source"], border=True,
              help=info["detail"] + (f" · {info['fallback_reason']}" if info["fallback_reason"] else ""))
    c2.metric("정합성 검사", f"{n_ok} / {len(checks)} 통과", border=True,
              delta="모두 통과" if n_ok == len(checks) else f"{len(checks) - n_ok}건 확인 필요",
              delta_color="normal" if n_ok == len(checks) else "inverse", delta_arrow="off")
    c3.metric("검사 소요", f"{rep['sec']:.2f}초", border=True, help="앱 시작 시 1회 실행 후 캐시")
    c4.metric("분석 단위", "229 × 6", border=True, delta="시군구 × 연도 = 1,374행", delta_color="off", delta_arrow="off")

    tabs = st.tabs([":material/fact_check: 정합성 검사", ":material/calculate: 지표·위험유형", ":material/handyman: 데이터 보정",
                    ":material/database: DB 구조 (MySQL)", ":material/edit_note: 명세서와 다른 점"])
    with tabs[0]:
        st.caption("앱 실행 시 common/integrity.py가 자동으로 확인합니다. SQL ↔ CSV 항목은 sql/02_view.sql · 03_app_queries.sql을 "
                   "메모리 DB에서 실제로 실행해 pandas 계산과 1:1로 대조한 결과입니다.")
        show = checks.assign(결과=checks["ok"].map({True: "통과", False: "확인 필요"}))[
            ["결과", "group", "name", "expected", "actual", "note"]].rename(
            columns={"group": "구분", "name": "검사 항목", "expected": "기대값", "actual": "실제값", "note": "비고"})
        st.dataframe(show, hide_index=True, width="stretch", height=min(42 + 35 * len(show), 1300),
                     column_config={"결과": st.column_config.TextColumn(width="small"),
                                    "구분": st.column_config.TextColumn(width="small"),
                                    "검사 항목": st.column_config.TextColumn(width="medium"),
                                    "비고": st.column_config.TextColumn(width="large")})

    with tabs[1]:
        l, r = st.columns([1, 1], gap="large")
        with l:
            st.markdown("""
**4대 지표 (v_district_safety)**

| 지표 | 계산식 |
|---|---|
| 65세 이상 1,000명당 사고 | 고령운전 사고 ÷ 65세 이상 인구 × 1,000 |
| 치사율 (%) | 고령운전 사고 사망자 ÷ 고령운전 사고 × 100 |
| 고령운전 비중 (%) | 고령운전 사고 ÷ 전체 교통사고 × 100 |
| 자동차 1만 대당 사고 | 고령운전 사고 ÷ 자동차 등록대수 × 10,000 |

- 분모가 0이면 `NULLIF`로 계산하지 않습니다 (0 나누기 방지).
- **전국 평균**은 시군구 값의 단순 평균이 아니라 `SUM(사고) ÷ SUM(인구)` 가중 평균입니다.
- MySQL `DECIMAL` 정밀도 손실(8.946 → 8.900)을 막기 위해 *곱한 뒤 나누는* 순서로 계산합니다.
""")
        with r:
            st.markdown("**위험유형 판정 (연도별 전국 평균 기준 4사분면)**")
            rows = []
            for code, rt in RISK_TYPES.items():
                prios = sorted([(p, s) for rc, s, p in RISK_STAGE_MAP if rc == code])
                rows.append({"유형": rt["label"], "조건": rt["axis"],
                             "1순위 안내": STAGES[prios[0][1]]["short"],
                             "2순위 안내": STAGES[prios[1][1]]["short"]})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.markdown("""
- 빈도↑ = 1,000명당 사고 ≥ 전국 평균, 치사율↑ = 치사율 ≥ 전국 평균
- 판정은 **반올림 전 값**으로, 화면 표시는 반올림 값으로 합니다 (경계값 오판 방지).
- 사고가 적은 지역(20건 미만)은 사망 1명으로 치사율이 크게 변하므로 추이 화면에서 기본 제외하고, 진단 화면에서는 경고를 함께 보여줍니다.
""")

    with tabs[2]:
        a = rep["audit"]
        g = a.get("gunwi_raw_rows", [])
        g_txt = ", ".join(f"{r['연도']}년 {r['법정동코드']}:{r['사고건수']}건/사망 {r['사망자수']}" for r in g)
        fa = a.get("faq", {})
        st.markdown(f"""
**① 군위군 행정구역 변경 (2023.7 경북 → 대구 편입)**
- 사고 원본의 코드 1912(경북 군위군)를 2235(대구 군위군)로 통일했습니다.
- **2023년은 편입 전후로 두 행에 나뉘어 기록**되어 있어(코드만 바꾸면 1,375행), (연도, 코드)로 합산해 1,374행을 맞췄습니다.
- 원본 기록: {g_txt}

**② 사고 데이터 결합** — 고령운전 사고(사망·부상)와 전체 사고 건수를 (연도, 지역코드)로 결합 · 결합 누락 {a.get('accident_unmatched', 0)}건

**③ 지도 경계 250 → 229** — 2018년 GeoJSON의 일반구(수원시장안구 등)를 시 단위로 경계 병합(dissolve)하고,
`세종시 → 세종특별자치시`, `인천 남구 → 미추홀구`, `군위군 → 대구` 이름을 보정했습니다. 공유 경계를 한 번에 단순화해 지역 사이 틈이 생기지 않습니다.

**④ 시도 '전국' 행 제외** — 면허·차주 CSV의 '전국' 행은 테이블에서 빼고, 17개 시도 합계가 '전국' 행과 정확히 같은지 별도 검산했습니다.

**⑤ FAQ 통합** — 원본 10개 파일 {fa.get('raw_rows', 252)}건 → 같은 기관의 중복 {fa.get('duplicates_removed', 7)}건 제거 → {fa.get('rows', 245)}건.
연락처 {fa.get('masked_phone', 0)}건을 `[연락처 마스킹]`으로 바꾸었고(인증번호 같은 `제2023-377호`는 보존), 키워드 규칙으로 S1~S5 단계를 자동 분류했습니다.
고령운전과 거리가 먼 사업자·시스템 문의는 ‘핵심 아님’으로 표시해 기본 화면에서 숨깁니다(핵심 {fa.get('core_rows', 0)}건).
""")

    with tabs[3]:
        st.graphviz_chart(ER_DOT, width="stretch")
        st.markdown("""
- 10개 테이블 + 1개 뷰: `sql/01_schema.sql` (InnoDB · utf8mb4 · FK · FULLTEXT ngram · 기준 데이터 시드) / `sql/02_view.sql`
- 기준 데이터(시도·위험유형·단계·연결표)는 `common/constants.py`가 원본이고, SQL 시드는 `python -m common.seed_sql --write`로 생성합니다.
- 앱이 실행하는 쿼리: `sql/03_app_queries.sql` — 맞춤 FAQ(`ROW_NUMBER() OVER`), 급상승(`LAG() OVER`)
- **MySQL 우선 · CSV 자동 폴백**: 연결 정보가 없거나 실패하면 같은 조인 로직을 pandas로 계산합니다. 두 경로의 결과는 ‘정합성 검사’ 탭에서 1:1로 대조됩니다.
""")
        st.code("""# 1) 접속 정보: .env.example 을 .env 로 복사한 뒤 값 채우기 (.env 는 커밋되지 않음)
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=********
MYSQL_DATABASE=silverdrive

# 2) 적재 (스키마·시드 → 10개 테이블 → 뷰 → 검증), 구조를 바꿨을 때는 --reset
python -m common.load_mysql

# 3) 실행 — 사이드바에 'MySQL 연결됨'이 표시됩니다
streamlit run app.py""", language="bash")

    with tabs[4]:
        st.markdown("""
| 항목 | 명세서 | 실제 데이터 기준 계산 | 처리 |
|---|---|---|---|
| 전남 곡성군 위험유형 | 치명사고 주의(R2) 예시 | 2020–2024년 R2 → **2025년 R1(복합 고위험)** — 1,000명당 사고 5.61건이 전국 평균 4.23건을 넘음 | 판정 규칙을 그대로 적용하고, 추이 화면에서 ‘R2 → R1 전환’ 사례로 소개 |
| 군위군 2023년 | 1912 → 2235 코드 보정 | 2023년 원본이 1912(17건)·2235(28건) **두 행으로 분할** | 코드 보정 후 합산 (정제본 45건과 일치) |
| 치사율 표기 | 1.84% | 1.838% (반올림 전) | 표시는 소수 둘째 자리, 판정은 반올림 전 값 |
""")
        st.caption("명세서 6절의 실측 수치(전국 4.23건·1.84%, 강남 8.95건·0.23%, 의성 6.25%, 곡성 9.52%, 나주 7.29건·4.09%)는 "
                   "‘정합성 검사’ 탭에서 모두 일치함을 확인할 수 있습니다.")
