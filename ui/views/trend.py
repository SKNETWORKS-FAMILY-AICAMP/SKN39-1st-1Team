"""③ 6개년 위험 변화 & 경보 — 4사분면 · 궤적 · 급상승 Top10 · 위험유형 전환."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from registrations import analytics
from ui import charts
from ui import insights
from ui import store
from ui import components as ui
from common.constants import (LATEST_YEAR, MIN_SAMPLE_DEFAULT, RISK_TYPES, TREND_HIGHLIGHTS, YEARS)

SURGE_METRICS = {"acc_per_1k_pop65": "1,000명당 사고 증가", "fatality_rate": "치사율 증가"}


def _goto_diagnose(code: str, year: int) -> None:
    ui.goto("diagnose", region=code, year=year)


def _on_transition_select() -> None:
    ev = st.session_state.get("tr_table")
    try:
        rows = ev["selection"]["rows"]
    except (KeyError, TypeError):
        return
    codes = st.session_state.get("_tr_table_codes", [])
    if rows and rows[0] < len(codes):
        ui.set_ctx(tr_pick=codes[rows[0]])


def render() -> None:
    regions = store.regions()
    codes = regions["region_code"].tolist()
    names = store.region_names()
    default_hl = [store.find_region(*r) for r in TREND_HIGHLIGHTS]

    ui.hero("6개년 위험 변화 & 경보",
            "사고 빈도(가로)와 치사율(세로)로 229개 시군구를 4개 위험유형에 배치하고, 2020→2025년 이동 궤적과 "
            "<b>위험이 빠르게 커진 지역</b>을 찾아냅니다.", eyebrow="③ 📈 추이 · 경보")

    mk, mcb = ui.bind("tr_min", True)
    with st.container(border=True, key="card_tr_insight"):
        ch = store.changes(2021, LATEST_YEAR)
        trans = analytics.risk_transitions(ch)
        st.html(ui.insight_list(insights.trend_insights(ch, trans, store.streak("acc_per_1k_pop65", LATEST_YEAR),
                                                        2021, LATEST_YEAR, store.view())))

    # ── 4사분면 ─────────────────────────────────────────────────────────
    st.space("small")
    yk, ycb = ui.bind("tr_year", LATEST_YEAR, YEARS)
    hk, hcb = ui.bind("tr_highlight", default_hl, codes)
    tk, tcb = ui.bind("tr_traj", True)
    with st.container(border=True, key="card_quadrant"):
        ui.section("위험 4사분면", "십자 점선 = 그해 전국 평균 · 점 색 = 위험유형 · 선 = 강조 지역의 2020→2025 이동 경로")
        c1, c2, c3 = st.columns([1.2, 1.6, 1], vertical_alignment="bottom")
        with c1:
            st.select_slider("연도", YEARS, key=yk, on_change=ycb)
        with c2:
            st.multiselect("강조할 지역 (궤적)", codes, format_func=lambda c: names[c], key=hk, on_change=hcb,
                           max_selections=6, placeholder="지역을 골라 궤적을 그려 보세요")
        with c3:
            st.toggle(f"소표본 제외 (사고 {MIN_SAMPLE_DEFAULT}건 미만)", key=mk, on_change=mcb,
                      help="사고가 적은 곳은 사망 1명만으로 치사율이 크게 흔들립니다. 기본값으로 제외합니다.")
            st.toggle("궤적 표시", key=tk, on_change=tcb)
        year = int(ui.ctx("tr_year"))
        min_acc = MIN_SAMPLE_DEFAULT if ui.ctx("tr_min") else 0
        snap = store.snapshot(year)
        shown = snap[snap["elderly_accidents"] >= min_acc] if min_acc else snap
        hidden = len(snap) - len(shown)
        highlights = ui.ctx("tr_highlight") or []
        traj = None
        if ui.ctx("tr_traj") and highlights:
            v = store.view()
            traj = v[v["region_code"].isin(highlights)]
        nat_x, nat_y = float(snap["nat_acc_per_1k_pop65"].iloc[0]), float(snap["nat_fatality_rate"].iloc[0])
        y_cap = None if min_acc else float(snap["fatality_rate"].quantile(0.985)) * 1.15
        fig = charts.quadrant(shown, nat_x, nat_y, highlights, traj, y_cap=y_cap, height=640)
        st.plotly_chart(fig, width="stretch", theme=None, config=ui.plotly_config("risk_quadrant"), key="tr_quadrant",
                        alt=f"{year}년 시군구 위험 4사분면 산점도")
        notes = [f"{year}년 전국 평균: 1,000명당 {nat_x:.2f}건 · 치사율 {nat_y:.2f}%"]
        if hidden:
            notes.append(f"사고 {min_acc}건 미만 {hidden}곳은 숨김")
        if y_cap:
            notes.append(f"치사율 {y_cap:.0f}% 초과 극단값은 축 밖")
        ui.source_note(" · ".join(notes) + " · 궤적의 위치는 연도별 값, 십자선은 선택 연도 기준")

    # ── 위험유형 구성 변화 ─────────────────────────────────────────────
    st.space("small")
    l, r = st.columns([1, 1.25], gap="large")
    with l, st.container(border=True, key="card_share"):
        ui.section("연도별 위험유형 구성", "229곳이 어느 유형에 속했는지 — 막대 안 숫자 = 지역 수")
        st.plotly_chart(charts.risk_share_bars(store.risk_matrix(), height=330), width="stretch", theme=None,
                        config=ui.plotly_config("risk_share"), key="tr_share")

    # ── 급상승 Top 10 ──────────────────────────────────────────────────
    sk, scb = ui.bind("tr_start", 2021, YEARS[:-1])
    ek, ecb = ui.bind("tr_end", LATEST_YEAR, YEARS[1:])
    gk, gcb = ui.bind("tr_metric", "acc_per_1k_pop65", list(SURGE_METRICS))
    with r, st.container(border=True, key="card_surge"):
        ui.section("위험도 급상승 Top 10", "시작 연도 대비 증가폭 (LAG 윈도우 함수와 같은 계산) · 두 해 모두 소표본 기준 충족 지역만")
        c1, c2 = st.columns(2, vertical_alignment="bottom")
        with c1:
            st.selectbox("시작 연도", YEARS[:-1], key=sk, on_change=scb, format_func=lambda y: f"{y}년")
        with c2:
            st.selectbox("종료 연도", YEARS[1:], key=ek, on_change=ecb, format_func=lambda y: f"{y}년")
        st.segmented_control("순위 기준", list(SURGE_METRICS), format_func=SURGE_METRICS.get, key=gk, on_change=gcb,
                             required=True, width="stretch")
        start, end, metric = int(ui.ctx("tr_start")), int(ui.ctx("tr_end")), ui.ctx("tr_metric")
        if start >= end:
            st.warning("시작 연도는 종료 연도보다 앞서야 합니다.", icon="⚠️")
        else:
            changes = store.changes(start, end)
            top = analytics.surge_top(changes, metric, min_acc if min_acc else 1, 10)
            st.plotly_chart(charts.surge_bars(top, metric, start, end, height=400), width="stretch", theme=None,
                            config=ui.plotly_config("surge_top10"), key="tr_surge")
            st.caption("막대 옆 아이콘 = 종료 연도 위험유형 · 괄호 = 시작 → 종료 값")

    # ── 위험유형 악화 지역 ─────────────────────────────────────────────
    st.space("small")
    with st.container(border=True, key="card_transitions"):
        s0, s1 = int(ui.ctx("tr_start")), int(ui.ctx("tr_end"))
        if s0 >= s1:
            s0, s1 = 2021, LATEST_YEAR
        chg = store.changes(s0, s1)
        tr = analytics.risk_transitions(chg)
        ui.section(f"위험유형이 나빠진 지역 ({s0}→{s1}년) · {len(tr)}곳",
                   "행을 선택하고 ‘진단 보기’를 누르면 그 지역 리포트로 이동합니다.")
        st.session_state["_tr_table_codes"] = tr["region_code"].tolist()
        df = pd.DataFrame({
            "지역": tr["display_name"],
            f"{s0}년 유형": tr["prev_risk"].map(lambda c: f"{RISK_TYPES[c]['icon']} {RISK_TYPES[c]['label']}"),
            f"{s1}년 유형": tr["risk_type_code"].map(lambda c: f"{RISK_TYPES[c]['icon']} {RISK_TYPES[c]['label']}"),
            "1,000명당 사고 변화": tr["delta_acc_per_1k"],
            "치사율 변화(%p)": tr["delta_fatality"],
            f"{s1}년 사고(건)": tr["elderly_accidents"],
        })
        st.dataframe(df, hide_index=True, width="stretch", height=320, key="tr_table", on_select=_on_transition_select,
                     selection_mode="single-row",
                     column_config={"1,000명당 사고 변화": st.column_config.NumberColumn(format="%+.2f"),
                                    "치사율 변화(%p)": st.column_config.NumberColumn(format="%+.2f"),
                                    f"{s1}년 사고(건)": st.column_config.NumberColumn(format="localized")})
        pick = ui.ctx("tr_pick")
        if pick in st.session_state["_tr_table_codes"]:
            st.button(f"🗺️ {names[pick]} 진단 보기", on_click=_goto_diagnose, args=(pick, s1), type="primary",
                      key="tr_go", icon=":material/arrow_forward:", icon_position="right")
        else:
            st.caption("표에서 지역을 선택하면 진단 화면으로 바로 이동할 수 있습니다.")
