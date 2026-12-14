"""② 두 지역 안전 비교 — 프리셋 · 6대 지표 · 레이더 · 6개년 추이 · 시도 면허/차주 맥락."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import charts
from ui import insights
from ui import store
from ui import components as ui
from common.constants import COMPARE_METRICS, COMPARE_PRESETS, LATEST_YEAR, METRICS, SERIES_A, SERIES_B, YEARS

LINE_METRICS = ["acc_per_1k_pop65", "fatality_rate", "elderly_acc_share", "elderly_accidents", "pop65"]


def _apply_preset(i: int) -> None:
    p = COMPARE_PRESETS[i]
    ui.set_ctx(cmp_a=store.find_region(*p["a"]), cmp_b=store.find_region(*p["b"]))


def _swap() -> None:
    a, b = ui.ctx("cmp_a"), ui.ctx("cmp_b")
    ui.set_ctx(cmp_a=b, cmp_b=a)


def _goto_diagnose(code: str) -> None:
    ui.goto("diagnose", region=code)


def _side(tag: str, cls: str, row: pd.Series) -> str:
    kv = [("1,000명당 사고", f"{row['acc_per_1k_pop65']:.2f}건"), ("치사율", f"{row['fatality_rate']:.2f}%"),
          ("고령운전 사고", f"{int(row['elderly_accidents']):,}건"), ("65세 이상", f"{int(row['pop65']):,}명")]
    kv_html = "".join(f"<span>{k} <b>{v}</b></span>" for k, v in kv)
    return (f'<div class="sd-side {cls}"><div class="sd-tag">{tag}</div><div class="sd-nm">{ui.esc(row["display_name"])}</div>'
            f'{ui.risk_badge(row["risk_type_code"], with_axis=True)}<div class="sd-kv">{kv_html}</div></div>')


def render() -> None:
    regions = store.regions()
    codes = regions["region_code"].tolist()
    names = store.region_names()

    ui.hero("두 지역 안전 비교",
            "자녀가 사는 도시와 부모님이 사는 고향, 또는 우리 지자체와 벤치마크 지역을 나란히 놓고 "
            "<b>6대 지표 · 6개년 추이 · 시도 면허/차량 맥락</b>을 비교합니다.", eyebrow="② A vs B", icon="balance")

    # ── 프리셋 ──────────────────────────────────────────────────────────────
    with st.container(horizontal=True, gap="small", key="cmp_presets"):
        st.html('<div class="sd-smallnote" style="padding-top:8px;font-weight:700">추천 비교</div>', width="content")
        for i, p in enumerate(COMPARE_PRESETS):
            st.button(p["label"], icon=f":material/{p['mi']}:", on_click=_apply_preset, args=(i,), key=f"preset_{i}", help=p["hint"])

    ak, acb = ui.bind("cmp_a", store.find_region(*COMPARE_PRESETS[0]["a"]), codes)
    bk, bcb = ui.bind("cmp_b", store.find_region(*COMPARE_PRESETS[0]["b"]), codes)
    yk, ycb = ui.bind("cmp_year", LATEST_YEAR, YEARS)
    c1, c2, c3, c4 = st.columns([1, 0.14, 1, 0.55], vertical_alignment="bottom")
    with c1, st.container(key="cmp_sel_a"):
        st.selectbox(":material/circle: 지역 A", codes, format_func=lambda c: names[c], key=ak, on_change=acb)
    with c2:
        st.button("", icon=":material/swap_horiz:", on_click=_swap, help="A와 B 바꾸기", key="cmp_swap", width="stretch")
    with c3, st.container(key="cmp_sel_b"):
        st.selectbox(":material/circle: 지역 B", codes, format_func=lambda c: names[c], key=bk, on_change=bcb)
    with c4:
        st.selectbox(":material/calendar_month: 기준 연도", YEARS, key=yk, on_change=ycb, format_func=lambda y: f"{y}년")
    a_code, b_code, year = ui.ctx("cmp_a"), ui.ctx("cmp_b"), int(ui.ctx("cmp_year"))
    if a_code == b_code:
        st.info("A와 B에 같은 지역이 선택되어 있어요. 다른 지역을 골라 주세요.", icon=":material/info:")

    snap = store.snapshot(year)
    a = snap[snap["region_code"] == a_code].iloc[0]
    b = snap[snap["region_code"] == b_code].iloc[0]
    na, nb = a["display_name"], b["display_name"]

    st.html(f'<div class="sd-vs">{_side("지역 A", "a", a)}<div class="sd-mid">VS</div>{_side("지역 B", "b", b)}</div>')
    st.space("small")

    # ── 요약 + 지표 비교 ─────────────────────────────────────────────────
    left, right = st.columns([1, 1.45], gap="large")
    with left, st.container(border=True, key="card_cmp_summary"):
        ui.section("자동 요약", f"{year}년 기준 · 차이가 큰 지표부터")
        st.html(ui.insight_list(insights.compare_summary(a, b, na, nb)))
        b1, b2 = st.columns(2)
        with b1:
            st.button(f"{a['sigungu_name']} 진단", icon=":material/circle:", on_click=_goto_diagnose, args=(a_code,), width="stretch", key="cmp_da")
        with b2:
            st.button(f"{b['sigungu_name']} 진단", icon=":material/circle:", on_click=_goto_diagnose, args=(b_code,), width="stretch", key="cmp_db")
    with right, st.container(border=True, key="card_cmp_metrics"):
        ui.section("6대 지표 비교", "지표마다 단위가 달라 칸을 나눠 그렸습니다 · 점선 = 전국 평균")
        nat = store.national().set_index("year").loc[year]
        nat_map = {"acc_per_1k_pop65": float(a["nat_acc_per_1k_pop65"]), "fatality_rate": float(a["nat_fatality_rate"]),
                   "elderly_acc_share": float(nat["elderly_acc_share"]),
                   "pop65": float(snap["pop65"].mean()), "total_vehicles": float(snap["total_vehicles"].mean()),
                   "elderly_accidents": float(snap["elderly_accidents"].mean())}
        tab1, tab2 = st.tabs([":material/bar_chart: 지표별 막대", ":material/radar: 레이더 (전국 백분위)"])
        with tab1:
            st.plotly_chart(charts.compare_panels(a, b, a["sigungu_name"], b["sigungu_name"], COMPARE_METRICS, nat_map),
                            width="stretch", theme=None, config=ui.plotly_config("compare_metrics"), key="cmp_panels")
            st.caption("건수 지표(인구·차량·사고)의 점선은 전국 합계가 아니라 229개 시군구 평균입니다.")
        with tab2:
            pct_a = [float(a[f"pct_{m}"]) if f"pct_{m}" in a else float((snap[m] <= a[m]).mean() * 100) for m in COMPARE_METRICS]
            pct_b = [float(b[f"pct_{m}"]) if f"pct_{m}" in b else float((snap[m] <= b[m]).mean() * 100) for m in COMPARE_METRICS]
            labels = [METRICS[m]["short"] for m in COMPARE_METRICS]
            st.plotly_chart(charts.radar(pct_a, pct_b, labels, a["sigungu_name"], b["sigungu_name"]), width="stretch",
                            theme=None, config=ui.plotly_config("compare_radar"), key="cmp_radar")
            st.caption("바깥쪽일수록 229개 시군구 중 값이 큰 편(백분위). 점선 원 = 중간(50).")

    # ── 6개년 추이 ──────────────────────────────────────────────────────
    st.space("small")
    with st.container(border=True, key="card_cmp_line"):
        lk, lcb = ui.bind("cmp_metric", "acc_per_1k_pop65", LINE_METRICS)
        h1, h2 = st.columns([1, 1.4], vertical_alignment="bottom")
        with h1:
            ui.section("2020–2025 추이 겹쳐 보기", "점선 = 전국 평균 (비율 지표만)")
        with h2:
            st.pills("지표", LINE_METRICS, format_func=lambda m: METRICS[m]["short"], key=lk, on_change=lcb,
                     required=True, label_visibility="collapsed")
        metric = ui.ctx("cmp_metric")
        nat_df = store.national() if METRICS[metric]["kind"] == "rate" else None
        fig = charts.line_compare([(a["sigungu_name"], store.series(a_code), SERIES_A),
                                   (b["sigungu_name"], store.series(b_code), SERIES_B)], metric, nat_df, height=360)
        st.plotly_chart(fig, width="stretch", theme=None, config=ui.plotly_config("compare_trend"), key="cmp_line")

    # ── 시도 맥락 ───────────────────────────────────────────────────────
    st.space("small")
    sido = store.table("sido_master")
    lic = store.table("sido_elderly_license").merge(sido[["sido_code", "sido_short", "sido_name"]], on="sido_code")
    own = store.table("sido_owner_age_reg").merge(sido[["sido_code", "sido_short", "sido_name"]], on="sido_code")
    lic_y, own_y = lic[lic["year"] == year], own[own["year"] == year]
    sa, sb = a["sido_short"], b["sido_short"]
    with st.container(border=True, key="card_cmp_sido"):
        ui.section("시도 단위 맥락 — 면허 소지와 차량 소유",
                   "면허·차주 통계는 시도 단위로만 공개되어, 두 지역이 속한 시도를 강조해 보여줍니다.")
        l1, l2 = st.columns([1.25, 1], gap="large")
        with l1:
            hl = {sa: SERIES_A, sb: SERIES_B} if sa != sb else {sa: SERIES_A}
            nat_ratio = float(store.national().set_index("year").loc[year, "license65_ratio"])
            st.plotly_chart(charts.license_bars(lic_y, hl, nat_ratio), width="stretch", theme=None,
                            config=ui.plotly_config("license_by_sido"), key="cmp_lic")
            la = lic_y[lic_y["sido_short"] == sa].iloc[0]
            lb = lic_y[lic_y["sido_short"] == sb].iloc[0]
            txt = (f"{la['sido_name']}: 65세 이상 면허 {int(la['license65']):,}명 (75세 이상 {int(la['license75']):,}명)")
            if sa != sb:
                txt += f" · {lb['sido_name']}: {int(lb['license65']):,}명 (75세 이상 {int(lb['license75']):,}명)"
            st.caption(txt)
        with l2:
            rows = [(f"{sa} (A)", own_y[own_y["sido_short"] == sa].iloc[0])]
            if sb != sa:
                rows.append((f"{sb} (B)", own_y[own_y["sido_short"] == sb].iloc[0]))
            total = own_y[["reg_60s", "reg_70s", "reg_80s", "reg_90plus"]].sum()
            rows.append(("전국", total))
            st.html('<div class="sd-smallnote" style="font-weight:700;color:#1B2430;margin-bottom:-6px">'
                    '소유자 연령대별 차량 등록 비중 (60세 이상)</div>')
            st.plotly_chart(charts.owner_age_stack(rows, height=110 + 52 * len(rows)), width="stretch", theme=None,
                            config=ui.plotly_config("owner_age"), key="cmp_owner")
            share80 = []
            for label, r_ in rows:
                tot = float(r_[["reg_60s", "reg_70s", "reg_80s", "reg_90plus"]].sum())
                share80.append(f"{label} {float(r_['reg_80s'] + r_['reg_90plus']) / tot * 100:.1f}%")
            st.caption("80세 이상 합계 (80대 + 90세 이상) — " + " · ".join(share80) + "")

    with st.expander("비교표로 보기", icon=":material/table_view:"):
        metrics = COMPARE_METRICS + ["elderly_deaths", "acc_per_10k_cars"]
        data = {"지역": [f"A · {na}", f"B · {nb}"]}
        for metric in metrics:
            meta = METRICS[metric]
            label = f"{meta['label']} ({meta['unit']})"
            av, bv = a[metric], b[metric]
            data[label] = [ui.fmt_metric(metric, av, unit=False), ui.fmt_metric(metric, bv, unit=False)]
        st.dataframe(pd.DataFrame(data), hide_index=True, width="stretch")
