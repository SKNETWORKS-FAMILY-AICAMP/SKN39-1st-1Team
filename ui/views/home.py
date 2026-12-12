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

    ui.hero("우리 부모님 동네, 운전하기 안전할까요?",
            "전국 <b>229개 시군구</b>의 6년치(2020–2025) 고령운전 사고 데이터로 지역의 위험 구조를 진단하고, "
            "그 결과에 맞는 <b>면허·차량·반납 정보</b>까지 한 번에 연결해 드립니다.",
            eyebrow="🛡️ SilverDrive Korea · 전국 고령운전 안전진단 & 면허·차량 통합 가이드")
    st.space("small")

    # ── 페르소나 빠른 시작 ───────────────────────────────────────────────────
    cols = st.columns(3, gap="medium")
    cards = [
        ("card_p1", "👨‍👩‍👧 보호자", "부모님이 사시는 동네가 걱정된다면",
         "지역을 고르면 위험유형·전국 비교·맞춤 안내를 한 화면에서 봅니다. 예시: <b>경북 의성군</b>",
         "의성군 진단 바로 보기", _go_guardian, "primary"),
        ("card_p2", "🏛️ 지자체 · 정책 담당자", "우리 지역을 다른 곳과 견주어 보려면",
         "6대 지표와 6개년 추이를 나란히 비교합니다. 예시: <b>서울 강남구 vs 전남 나주시</b>",
         "벤치마크 비교 열기", _go_compare, "secondary"),
        ("card_p3", "🚗 고령 운전자 · 가족", "면허 갱신·반납·차량 정리가 궁금하다면",
         "도로교통공단·TS·자동차365·현대·기아의 Q&A <b>245건</b>을 상황별로 모았습니다.",
         "면허 자진반납 Q&A 보기", _go_qna, "secondary"),
    ]
    for col, (key, who, title, desc, label, cb, kind) in zip(cols, cards):
        with col, st.container(border=True, key=key):
            st.html(f'<div class="sd-eyebrow" style="margin-bottom:8px">{who}</div>'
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
        ui.section("한눈에 보는 6년", "")
        st.html(ui.insight_list(insights.national_insights(nat)))
        st.space("small")
        counts = store.risk_counts(LATEST_YEAR)
        ui.section(f"{LATEST_YEAR}년 위험유형 분포", "전국 평균(1,000명당 사고 · 치사율)을 기준으로 229곳을 4가지로 나눴습니다.")
        st.html(ui.risk_legend(counts))
        definitions = "".join(
            f'<div style="border-left:3px solid {risk["color"]};padding:6px 10px;margin:6px 0;line-height:1.5">'
            f'<div style="font-weight:700;color:{risk["ink"]}">{risk["icon"]} {ui.esc(risk["label"])}</div>'
            f'<div style="font-size:0.85rem;color:var(--sd-ink)">{ui.esc(risk["summary"])}</div></div>'
            for risk in RISK_TYPES.values()
        )
        st.html('<div style="margin:8px 0 10px">' + definitions + '</div>')
        st.button("전국 위험지도 보기", on_click=_go_map, icon=":material/map:", width="stretch", key="home_map")

    st.space("medium")
    ui.section("이렇게 활용하세요", "데이터 → 진단 → 행동, 세 단계로 이어집니다.")
    st.html("""
<div class="sd-flow">
  <div class="sd-f"><div class="sd-fn">STEP 1 · 데이터</div><div class="sd-ft">🗺️ 우리 지역 위치 확인</div>
    <div class="sd-fd">지도에서 시군구를 클릭하거나 검색하면, 1,000명당 사고·치사율·고령운전 비중을 전국 평균과 비교합니다.</div></div>
  <div class="sd-f"><div class="sd-fn">STEP 2 · 진단</div><div class="sd-ft">🚦 위험유형 판정</div>
    <div class="sd-fd">사고 빈도와 치사율로 <b>복합 고위험 · 치명사고 주의 · 도심 다발형 · 상대 안정형</b> 중 하나로 진단하고, 6년간 어떻게 변했는지 보여줍니다.</div></div>
  <div class="sd-f"><div class="sd-fn">STEP 3 · 행동</div><div class="sd-ft">💬 맞춤 안내 연결</div>
    <div class="sd-fd">위험유형에 맞춰 적성검사·긴급출동·ADAS·정기검사·자진반납 중 먼저 챙길 정보를 공공·제조사 Q&A에서 골라 드립니다.</div></div>
</div>""")
