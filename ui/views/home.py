"""홈 — 서비스 소개, 페르소나 빠른 시작, 전국 현황 요약."""
from __future__ import annotations

import streamlit as st

from ui import charts
from ui import insights
from ui import store
from ui import components as ui
from common.constants import COMPARE_PRESETS, GUARDIAN_REGION, LATEST_YEAR, RISK_TYPES


def _go_guardian() -> None:
    ui.goto("diagnose", region=store.find_region(*GUARDIAN_REGION), year=LATEST_YEAR, map_mode="risk", admin="all")


def _go_compare() -> None:
    p = COMPARE_PRESETS[1]
    ui.goto("compare", cmp_a=store.find_region(*p["a"]), cmp_b=store.find_region(*p["b"]), cmp_year=LATEST_YEAR)


def _go_qna() -> None:
    ui.goto("qna", faq_chip="#면허 자진반납", faq_query="", faq_stages=[], faq_orgs=[], faq_crawl="all", faq_page=1)


def _go_map() -> None:
    ui.goto("diagnose", map_mode="risk", year=LATEST_YEAR)


def render() -> None:
    nat = store.national()
    last, prev = nat.iloc[-1], nat.iloc[-2]

    hero_l, hero_r = st.columns([3.4, 1], gap="large", vertical_alignment="center")
    with hero_l:
        ui.hero("우리 동네 교통안전, 검진 결과를 확인해보세요.",
                "전국 <b>229개 시군구</b>의 6년치(2020–2025) 고령운전 사고 데이터로 지역의 위험 구조를 진단하고, "
                "그 결과에 맞는 <b>면허·차량·반납 정보</b>까지 한 번에 연결해 드립니다.",
                brand="우리 동네 건강검진", eyebrow="전국 고령운전 교통안전 진단 & 면허·차량 통합 가이드",
                icon="health_and_safety")
    with hero_r:
        st.html(f'<div class="sd-hero-art"><img src="{ui.asset_uri("home_hero.png")}" alt="안전한 우리 동네 그림"></div>')
    st.space("small")

    # ── 페르소나 빠른 시작 ───────────────────────────────────────────────────
    cols = st.columns(3, gap="medium")
    cards = [
        ("card_p1", "family_restroom", "보호자", "부모님이 사시는 동네가 걱정된다면",
         "지역을 고르면 위험유형·전국 비교·맞춤 안내를 한 화면에서 봅니다.",
         "의성군 진단 바로 보기", _go_guardian, "primary"),
        ("card_p2", "account_balance", "지자체 · 정책 담당자", "우리 지역을 다른 곳과 견주어 보려면",
         "6대 지표와 6개년 추이를 나란히 비교합니다.",
         "벤치마크 비교 열기", _go_compare, "secondary"),
        ("card_p3", "directions_car", "고령 운전자 · 가족", "면허 갱신·반납·차량 정리가 궁금하다면",
         "",
         "면허 자진반납 Q&A 보기", _go_qna, "secondary"),
    ]
    avatars = ["persona_guardian.png", "persona_gov.png", "persona_driver.png"]
    for col, avatar, (key, icon, who, title, desc, label, cb, kind) in zip(cols, avatars, cards):
        with col, st.container(border=True, key=key):
            st.html(f'<div class="sd-persona-head"><img src="{ui.asset_uri(avatar)}" alt="{ui.esc(who)}">'
                    f'<span class="sd-eyebrow">{ui.mi(icon)}{ui.esc(who)}</span></div>'
                    f'<div class="sd-persona-title">{ui.esc(title)}</div><div class="sd-persona">{desc}</div>')
            st.button(label, on_click=cb, type=kind, width="stretch", key=f"btn_{key}", icon=":material/arrow_forward:",
                      icon_position="right")

    st.space("medium")

    # ── 전국 현황 KPI ────────────────────────────────────────────────────────
    ui.section(f"{LATEST_YEAR}년 전국 고령운전 현황", "카드 속 작은 선은 2020–2025년 흐름, 증감은 전년 대비입니다.")
    k = st.columns(4)
    with k[0], st.container(border=True, gap="small"):
        st.metric("고령운전 사고", f"{int(last['elderly_accidents']):,}건",
                  ui.fmt_signed(last["elderly_accidents"] - prev["elderly_accidents"], 0, "건"), delta_color="inverse",
                  delta_description="전년 대비", help="65세 이상 운전자가 가해자(1당사자)인 교통사고")
        charts.kpi_sparkline(nat["year"], nat["elderly_accidents"], "elderly_accidents",
                             "고령운전 사고", key="home_kpi_elderly_accidents")
    with k[1], st.container(border=True, gap="small"):
        st.metric("65세 이상 1,000명당 사고", f"{last['acc_per_1k_pop65']:.2f}건",
                  ui.fmt_signed(last["acc_per_1k_pop65"] - prev["acc_per_1k_pop65"], 2, "건"), delta_color="inverse",
                  delta_description="전년 대비",
                  help="고령운전 사고 ÷ 65세 이상 인구 × 1,000 — 인구 규모가 다른 지역을 공정하게 비교하는 기준")
        charts.kpi_sparkline(nat["year"], nat["acc_per_1k_pop65"], "acc_per_1k_pop65",
                             "65세 이상 1,000명당 사고", key="home_kpi_acc_per_1k_pop65")
    with k[2], st.container(border=True, gap="small"):
        st.metric("고령운전 사고 치사율", f"{last['fatality_rate']:.2f}%",
                  ui.fmt_signed(last["fatality_rate"] - prev["fatality_rate"], 2, "%p"), delta_color="inverse",
                  delta_description="전년 대비",
                  help="사망자 ÷ 사고 건수 × 100 (사고 100건당 사망자 수)")
        charts.kpi_sparkline(nat["year"], nat["fatality_rate"], "fatality_rate",
                             "고령운전 사고 치사율", key="home_kpi_fatality_rate")
    with k[3], st.container(border=True, gap="small"):
        st.metric("65세 이상 면허 소지자", f"{int(last['license65']) / 10000:,.1f}만 명",
                  ui.fmt_signed((last["license65"] - prev["license65"]) / 10000, 1, "만"), delta_color="off",
                  delta_description=f"전체 면허의 {last['license65_ratio']:.1f}%",
                  help="경찰청 운전면허 통계 — 17개 시도 합계 ('전국' 행과 일치 검증)")
        charts.kpi_sparkline(nat["year"], nat["license65"], "license65",
                             "65세 이상 면허 소지자", key="home_kpi_license65")

    st.space("small")
    left, right = st.columns([1.35, 1], gap="large")
    with left, st.container(border=True, key="card_trend"):
        ui.section("사고는 고령 인구보다 빠르게 늘었습니다", "2020년을 100으로 놓은 지수 — 세 지표의 증가 속도를 같은 눈금에서 비교")
        st.plotly_chart(charts.indexed_trend(nat), width="stretch", theme=None, config=ui.plotly_config("indexed_trend"),
                        key="home_trend")
        ui.source_note("출처: 도로교통공단 시군구별 교통사고 · KOSIS 주민등록인구 · 경찰청 운전면허 통계 (229개 시군구·17개 시도 합계)")
    with right, st.container(border=True, key="card_insight"):
        counts = store.risk_counts(LATEST_YEAR)
        ui.section(f"{LATEST_YEAR}년 위험유형 분포", "전국 평균(1,000명당 사고 · 치사율)을 기준으로 229곳을 4가지로 나눴습니다.")
        st.html(ui.risk_legend(counts))
        definitions = "".join(
            f'<div style="border-left:3px solid {risk["color"]};padding:6px 10px;margin:6px 0;line-height:1.5">'
            f'<div style="font-weight:700;color:{risk["ink"]}">{ui.mi(risk["mi"])} {ui.esc(risk["label"])}</div>'
            f'<div style="font-size:0.85rem;color:var(--sd-ink)">{ui.esc(risk["summary"])}</div></div>'
            for risk in RISK_TYPES.values()
        )
        st.html('<div style="margin:8px 0 10px">' + definitions + '</div>')
        st.button("전국 위험지도 보기", on_click=_go_map, icon=":material/map:", width="stretch", key="home_map")
        with st.expander("한눈에 보는 6년", icon=":material/insights:", expanded=False, key="home_six_years"):
            st.html(ui.insight_list(insights.national_insights(nat)))

