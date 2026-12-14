"""① 우리 지역 안전진단 — 전국 KPI · 단계구분도 · 진단 리포트 · 위험유형 맞춤 FAQ."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import charts
from ui import insights
from ui import store
from ui import components as ui
from common.constants import (ADMIN_FILTERS, COUNT_METRICS, DEFAULT_REGION, LATEST_YEAR, METRICS, MIN_SAMPLE_DEFAULT,
                            RATE_METRICS, RISK_ORDER, RISK_TYPES, STAGES, YEARS)

MODES = {"risk": ":material/traffic: 위험유형", "rate": ":material/percent: 비율 지표", "count": ":material/tag: 건수 지표"}


# ── 콜백 ────────────────────────────────────────────────────────────────────
def _on_map_select() -> None:
    ev = st.session_state.get(st.session_state.get("_diag_map_key", "diag_map"))
    try:
        points = ev["selection"]["points"]
    except (KeyError, TypeError):
        return
    by_name = {v: k for k, v in store.region_names().items()}
    for p in points:
        loc = p.get("location")
        if loc and str(loc) in store.region_names():
            ui.set_ctx(region=str(loc), map_sel_region=str(loc))
            return
        cd = p.get("customdata")
        name = cd[0] if isinstance(cd, (list, tuple)) and cd else cd
        if isinstance(name, str) and name in by_name:
            ui.set_ctx(region=by_name[name], map_sel_region=by_name[name])
            return


def _on_table_select() -> None:
    ev = st.session_state.get("diag_table")
    try:
        rows = ev["selection"]["rows"]
    except (KeyError, TypeError):
        return
    codes = st.session_state.get("_diag_table_codes", [])
    if rows and rows[0] < len(codes):
        ui.set_ctx(region=codes[rows[0]])


def _goto_qna(stages: list[str]) -> None:
    ui.goto("qna", faq_stages=stages, faq_chip=None, faq_query="", faq_orgs=[], faq_crawl="all", faq_page=1)


def _goto_compare(code: str) -> None:
    other = store.find_region(*DEFAULT_REGION)
    if other == code:
        other = store.find_region("경북", "의성군")
    ui.goto("compare", cmp_a=other, cmp_b=code)


# ── 화면 ────────────────────────────────────────────────────────────────────
def _kpis(year: int) -> None:
    nat = store.national().set_index("year")
    cur = nat.loc[year]
    prev = nat.loc[year - 1] if year - 1 in nat.index else None
    hist = nat.loc[:year]

    def delta(col: str, dec: int, unit: str, scale: float = 1.0) -> str | None:
        if prev is None:
            return None
        return ui.fmt_signed((cur[col] - prev[col]) / scale, dec, unit)

    desc = f"{year - 1}년 대비" if prev is not None else None
    cols = st.columns(5)
    specs = [
        ("65세 이상 인구", f"{cur['pop65'] / 10000:,.1f}만 명", delta("pop65", 1, "만", 10000), "off", "pop65",
         "주민등록 기준 65세 이상 인구 (229개 시군구 합계)"),
        ("고령운전 사고", f"{int(cur['elderly_accidents']):,}건", delta("elderly_accidents", 0, "건"), "inverse",
         "elderly_accidents", METRICS["elderly_accidents"]["help"]),
        ("1,000명당 사고", f"{cur['acc_per_1k_pop65']:.2f}건", delta("acc_per_1k_pop65", 2, "건"), "inverse",
         "acc_per_1k_pop65", METRICS["acc_per_1k_pop65"]["help"]),
        ("치사율", f"{cur['fatality_rate']:.2f}%", delta("fatality_rate", 2, "%p"), "inverse", "fatality_rate",
         METRICS["fatality_rate"]["help"]),
        ("고령운전 사망자", f"{int(cur['elderly_deaths']):,}명", delta("elderly_deaths", 0, "명"), "inverse",
         "elderly_deaths", METRICS["elderly_deaths"]["help"]),
    ]
    for col, (label, value, dv, color, key, help_) in zip(cols, specs):
        with col, st.container(border=True, gap="small"):
            st.metric(label, value, dv, delta_color=color, help=help_, delta_description=desc)
            charts.kpi_sparkline(hist.index, hist[key], key, label, key=f"diag_kpi_{key}")


def _report(row: pd.Series, prev_row: pd.Series | None, snap: pd.DataFrame, year: int) -> None:
    nat = store.national().set_index("year").loc[year]
    st.html(f'<div class="sd-report-head"><span class="sd-name">{ui.esc(row["display_name"])}</span>'
            f'{ui.risk_badge(row["risk_type_code"], large=True)}<span class="sd-year">{year}년 기준 진단</span></div>')
    risk = RISK_TYPES[row["risk_type_code"]]
    st.html(f'<div class="sd-comment" style="background:{risk["tint"]}">{insights.diagnosis_comment(row, prev_row)}</div>')

    rows = []
    n = len(snap)
    specs = [("acc_per_1k_pop65", row["nat_acc_per_1k_pop65"]), ("fatality_rate", row["nat_fatality_rate"]),
             ("elderly_acc_share", nat["elderly_acc_share"]), ("acc_per_10k_cars", nat["acc_per_10k_cars"])]
    for metric, nat_v in specs:
        v = float(row[metric])
        smax = max(float(snap[metric].quantile(0.98)), v, float(nat_v)) * 1.06
        rank = int(snap.loc[snap["region_code"] == row["region_code"], f"rank_{metric}"].iloc[0])
        rows.append(ui.metric_row(metric, v, float(nat_v), rank, n, smax))
    st.html("".join(rows))
    st.html('<div class="sd-smallnote">막대 = 이 지역 값, 세로선 = 전국 평균 · 순위는 값이 높은(위험한) 순서</div>')

    note = insights.small_sample_note(row, MIN_SAMPLE_DEFAULT)
    if note:
        st.warning(note, icon=":material/warning:")
    chips = [ui.chip(f"고령운전 사고 {int(row['elderly_accidents']):,}건"),
             ui.chip(f"사망 {int(row['elderly_deaths']):,}명"), ui.chip(f"부상 {int(row['elderly_injuries']):,}명"),
             ui.chip(f"65세 이상 {int(row['pop65']):,}명"), ui.chip(f"등록차량 {int(row['total_vehicles']):,}대")]
    st.html(f'<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:4px">{"".join(chips)}</div>')


def render() -> None:
    regions = store.regions()
    codes = regions["region_code"].tolist()
    names = store.region_names()

    ui.hero("우리 지역 안전진단",
            "지도를 클릭하거나 시군구를 검색하세요. 그 지역의 <b>위험유형</b>과 <b>전국 대비 위치</b>, "
            "그리고 <b>먼저 챙길 안전 정보</b>를 바로 알려드립니다.", eyebrow="① 데이터 → 진단 → 행동", icon="map",
            aside=ui.howto_steps([
                ("location_on", "지역 확인", "지도에서 시군구를 클릭하거나 검색하면 1,000명당 사고·치사율·고령운전 비중을 전국 평균과 비교합니다."),
                ("traffic", "위험유형 판정", "사고 빈도와 치사율로 복합 고위험·치명사고 주의·도심 다발형·상대 안정형 중 하나로 진단하고 6년 변화를 보여줍니다."),
                ("forum", "맞춤 안내", "위험유형에 맞춰 적성검사·긴급출동·ADAS·정기검사·자진반납 중 먼저 챙길 정보를 공공·제조사 Q&A에서 골라 드립니다."),
            ]))

    # ── 기준 연도 + 전국 KPI ────────────────────────────────────────────────
    yk, ycb = ui.bind("year", LATEST_YEAR, YEARS)
    h1, h2 = st.columns([1, 1], vertical_alignment="bottom")
    with h1:
        ui.section("전국 현황", "선택한 연도의 229개 시군구 합계 · 증감은 전년 대비")
    with h2:
        st.segmented_control("기준 연도", YEARS, key=yk, on_change=ycb, required=True, width="stretch",
                             format_func=str, label_visibility="collapsed")
    year = int(ui.ctx("year"))
    _kpis(year)
    st.space("small")

    # ── 지도 설정 ──────────────────────────────────────────────────────────
    mk, mcb = ui.bind("map_mode", "risk", list(MODES))
    rk_, rcb_ = ui.bind("rate_metric", "acc_per_1k_pop65", RATE_METRICS)
    ck, ccb = ui.bind("count_metric", "elderly_accidents", COUNT_METRICS)
    ak, acb = ui.bind("admin", "all", list(ADMIN_FILTERS))
    regk, regcb = ui.bind("region", store.find_region(*DEFAULT_REGION), codes)

    with st.container(border=True, key="soft_controls"):
        c0, c1, c2 = st.columns([1.25, 1.35, 1], vertical_alignment="bottom")
        with c0:
            st.selectbox(":material/search: 시군구 검색 (지도 클릭도 가능)", codes, format_func=lambda c: names[c], key=regk,
                         on_change=regcb, placeholder="예: 의성, 강남, 나주",
                         help="지역명 일부만 입력해도 찾을 수 있습니다. 지도에서 지역을 클릭해도 됩니다.")
        with c1:
            st.segmented_control("지도에 표시할 정보", list(MODES), format_func=MODES.get, key=mk, on_change=mcb,
                                 required=True, width="stretch")
        with c2:
            st.segmented_control("행정구역", list(ADMIN_FILTERS), key=ak, on_change=acb, required=True, width="stretch",
                                 format_func=lambda k: {"all": "전체", "metro": "특별·광역시", "province": "도"}[k],
                                 help=" · ".join(f"{v}" for v in ADMIN_FILTERS.values()))
        mode = ui.ctx("map_mode")
        if mode == "rate":
            st.pills("비율 지표 — 인구·차량 규모를 보정해 지역끼리 공정하게 비교", RATE_METRICS,
                     format_func=lambda m: METRICS[m]["short"], key=rk_, on_change=rcb_, required=True)
            metric = ui.ctx("rate_metric")
        elif mode == "count":
            st.pills("건수 지표 — 절대 규모 (인구가 많은 곳이 크게 보입니다)", COUNT_METRICS,
                     format_func=lambda m: METRICS[m]["short"], key=ck, on_change=ccb, required=True)
            metric = ui.ctx("count_metric")
        else:
            metric = "acc_per_1k_pop65"

    left, right = st.columns([1.2, 1], gap="large")
    with left, st.container(border=True, key="card_map"):
        ui.section("전국 시군구 지도", "", step="STEP 1")
        snap = store.snapshot(year)
        admin = ui.ctx("admin")
        visible = None
        if admin != "all":
            visible = set(regions.loc[regions["is_metro"] == (admin == "metro"), "region_code"])
        region = ui.ctx("region")
        shown = snap if visible is None else snap[snap["region_code"].isin(visible)]
        if mode == "risk":
            counts = {k: int((shown["risk_type_code"] == k).sum()) for k in RISK_ORDER}
            st.html(ui.risk_legend(counts))
        else:
            m = METRICS[metric]
            st.html(f'<div class="sd-smallnote" style="margin:2px 0 6px 0"><b style="color:#1B2430">{ui.esc(m["label"])}</b>'
                    f' — {ui.esc(m["help"])}. 색이 진할수록 값이 큽니다 (상위 3%는 가장 진한 색).</div>')
        geo = store.geo()
        pin = geo["meta"]["label_points"].get(region)
        fig = charts.choropleth(snap, geo["geojson"], mode, metric, region, visible, tuple(pin) if pin else None,
                                height=640)
        # 검색·표·다른 화면에서 지역이 바뀌면 지도 위젯을 새로 만들어 이전 클릭 선택을 비운다
        # (그래야 예전에 클릭했던 지역을 다시 클릭해도 선택 이벤트가 발생한다)
        epoch = int(ui.ctx("map_epoch", 0))
        if region != st.session_state.get("_diag_last_region") and region != ui.ctx("map_sel_region"):
            epoch += 1
            ui.set_ctx(map_epoch=epoch)
        st.session_state["_diag_last_region"] = region
        map_key = f"diag_map_{epoch}"
        st.session_state["_diag_map_key"] = map_key
        st.plotly_chart(fig, key=map_key, on_select=_on_map_select, selection_mode="points", theme=None,
                        width="stretch", config=ui.plotly_config("우리동네건강검진_map"),
                        alt=f"{year}년 전국 229개 시군구 {MODES[mode]} 지도")
        ui.source_note("지도를 클릭하면 오른쪽 진단이 바뀝니다 · 휠 대신 우측 상단 +/− 로 확대 · "
                       "경계: 2018 시군구 250개 → 표준 229개로 병합(일반구→시, 군위군→대구)")

    with right, st.container(border=True, key="card_report"):
        ui.section("진단 리포트", "", step="STEP 2")
        row = snap[snap["region_code"] == region].iloc[0]
        prev_snap = store.snapshot(year - 1) if year > YEARS[0] else None
        prev_row = None
        if prev_snap is not None:
            pr = prev_snap[prev_snap["region_code"] == region]
            prev_row = pr.iloc[0] if len(pr) else None
        _report(row, prev_row, snap, year)

        st.space("small")
        series = store.series(region)
        nat = store.national()
        t1, t2 = st.tabs([":material/show_chart: 1,000명당 사고 추이", ":material/show_chart: 치사율 추이"])
        with t1:
            st.plotly_chart(charts.region_trend(series, nat, "acc_per_1k_pop65", row["sigungu_name"], height=250),
                            width="stretch", theme=None, config=ui.plotly_config("trend_1k"), key="diag_tr1")
        with t2:
            st.plotly_chart(charts.region_trend(series, nat, "fatality_rate", row["sigungu_name"], height=250),
                            width="stretch", theme=None, config=ui.plotly_config("trend_fat"), key="diag_tr2")
        st.button(f"{ui.josa(row['sigungu_name'], '을/를')} 다른 지역과 비교", icon=":material/balance:", on_click=_goto_compare, args=(region,),
                  width="stretch", key="diag_to_compare")

    # ── STEP 3 · 맞춤 안전 가이드 ─────────────────────────────────────────
    st.space("small")
    risk = RISK_TYPES[row["risk_type_code"]]
    rec = store.recommend(region, year)
    with st.container(border=True, key="card_guide"):
        ui.section(f"{row['sigungu_name']} 맞춤 안전 가이드",
                   f"{ui.mi(risk['mi'], risk['ink'])} <b>{ui.esc(risk['label'])}</b> 지역에서 먼저 챙기면 좋은 정보를 공공·제조사 Q&A에서 골랐습니다.",
                   step="STEP 3")
        st.html(f'<div class="sd-comment" style="background:{risk["tint"]};margin-top:0">'
                f'<b style="color:{risk["ink"]}">{ui.mi("task_alt")} 이렇게 대비하세요</b> — {ui.esc(risk["action"])}</div>')
        stages_in_order = (rec.sort_values("recommend_priority")["stage_code"].drop_duplicates().tolist()
                           if len(rec) else [])
        cols = st.columns(max(len(stages_in_order), 1), gap="medium")
        for col, stage in zip(cols, stages_in_order):
            s = STAGES[stage]
            items = rec[rec["stage_code"] == stage]
            prio = int(items["recommend_priority"].iloc[0])
            with col:
                st.html(f'<div style="display:flex;align-items:center;gap:8px;margin:2px 0 8px 0">'
                        f'<span class="sd-chip" style="background:{"#1F3A5F" if prio == 1 else "#5B6B7F"};color:#fff">{prio}순위</span>'
                        f'<b style="font-size:1.02rem;color:#1B2430">{ui.mi(s["mi"])} {ui.esc(s["name"])}</b></div>')
                for i, (_, item) in enumerate(items.iterrows()):
                    ui.faq_card(item, expanded=(prio == 1 and i == 0), key=f"rec_{region}_{item['faq_id']}",
                                show_stage=False)
        if stages_in_order:
            st.button(f":material/forum: 전체 Q&A에서 {' · '.join(STAGES[s]['short'] for s in stages_in_order)} 더 보기",
                      on_click=_goto_qna, args=(stages_in_order,), type="primary", key="diag_more_qna",
                      icon=":material/arrow_forward:", icon_position="right")

    # ── 표로 보기 (지도 접근성 보완) ──────────────────────────────────────
    with st.expander(f"{year}년 시군구 순위표 — 표에서 행을 고르면 진단 지역이 바뀝니다", expanded=False,
                     icon=":material/table_view:"):
        sort_metric = metric if mode != "risk" else "acc_per_1k_pop65"
        t = shown.copy()
        if mode == "risk":
            t["_sev"] = t["risk_type_code"].map({"R1_COMPLEX": 3, "R2_FATAL": 2, "R3_FREQ": 1, "R4_STABLE": 0})
            t = t.sort_values(["_sev", sort_metric], ascending=[False, False])
        else:
            t = t.sort_values(sort_metric, ascending=False)
        st.session_state["_diag_table_codes"] = t["region_code"].tolist()
        table = pd.DataFrame({
            "지역": t["display_name"],
            "위험유형": t["risk_type_code"].map(lambda c: RISK_TYPES[c]["label"]),
            "1,000명당 사고(건)": t["acc_per_1k_pop65"],
            "치사율(%)": t["fatality_rate"],
            "고령운전 비중(%)": t["elderly_acc_share"],
            "고령운전 사고(건)": t["elderly_accidents"],
            "사망자(명)": t["elderly_deaths"],
            "65세 이상 인구(명)": t["pop65"],
        })
        st.dataframe(
            table, hide_index=True, width="stretch", height=420, key="diag_table", on_select=_on_table_select,
            selection_mode="single-row",
            column_config={
                "1,000명당 사고(건)": st.column_config.ProgressColumn(format="%.2f", min_value=0,
                                                                   max_value=float(snap["acc_per_1k_pop65"].max())),
                "치사율(%)": st.column_config.NumberColumn(format="%.2f"),
                "고령운전 비중(%)": st.column_config.NumberColumn(format="%.1f"),
                "고령운전 사고(건)": st.column_config.NumberColumn(format="localized"),
                "사망자(명)": st.column_config.NumberColumn(format="localized"),
                "65세 이상 인구(명)": st.column_config.NumberColumn(format="localized"),
            })
        st.download_button("이 표를 CSV로 내려받기", table.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"우리동네건강검진_{year}_시군구_진단.csv", mime="text/csv", on_click="ignore",
                           icon=":material/download:")
