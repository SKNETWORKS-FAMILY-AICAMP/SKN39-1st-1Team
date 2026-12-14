"""우리 동네 건강검진 — 전국 고령운전 교통안전 진단 & 면허·차량 통합 가이드

실행 (프로젝트 루트에서):  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from ui import store
from ui import components as ui
from common import paths
from common.constants import COMPARE_PRESETS, GUARDIAN_REGION, LATEST_YEAR
from ui.views import compare, diagnose, faq, home, method, trend


st.set_page_config(
    page_title="우리 동네 건강검진 · 고령운전 교통안전 진단",
    page_icon=":material/health_and_safety:",
    layout="wide",
    initial_sidebar_state="auto",
    menu_items={"About": "우리 동네 건강검진 — 전국 229개 시군구 고령운전 안전진단 & 면허·차량 통합 가이드 (2020–2025)"},
)

PAGES = {
    "home": st.Page(home.render, title="홈", icon=":material/home:", default=True),
    "diagnose": st.Page(diagnose.render, title="우리 지역 안전진단", icon=":material/map:", url_path="diagnose"),
    "compare": st.Page(compare.render, title="두 지역 안전 비교", icon=":material/balance:", url_path="compare"),
    "trend": st.Page(trend.render, title="6개년 위험 변화·경보", icon=":material/trending_up:", url_path="trend"),
    "qna": st.Page(faq.render, title="면허·차량·반납 Q&A", icon=":material/forum:", url_path="qna"),
    "method": st.Page(method.render, title="데이터·방법론", icon=":material/manage_search:", url_path="method"),
}

current = st.navigation(list(PAGES.values()), position="top")

# 콜백에서 예약한 페이지 이동 처리 (콜백 안에서는 switch_page를 쓸 수 없어 플래그로 넘긴다)
target = st.session_state.pop("_goto", None)
if target in PAGES and PAGES[target].url_path != current.url_path:
    st.switch_page(PAGES[target])

big_key, big_sync = ui.bind("big_text", False)
ui.inject_css(big_text=bool(ui.ctx("big_text")))
st.logo(str(paths.ASSETS_DIR / "logo.svg"), icon_image=str(paths.ASSETS_DIR / "logo_icon.svg"), size="large")


# ── 페르소나 빠른 시작 ────────────────────────────────────────────────────────
def _guardian() -> None:
    ui.goto("diagnose", region=store.find_region(*GUARDIAN_REGION), year=LATEST_YEAR, map_mode="risk", admin="all")
    st.session_state["_toast"] = (":material/family_restroom:", "보호자 빠른 진단 — 경북 의성군 결과를 열었어요. 검색창에서 다른 지역으로 바꿀 수 있어요.")


def _government() -> None:
    p = COMPARE_PRESETS[1]
    ui.goto("compare", cmp_a=store.find_region(*p["a"]), cmp_b=store.find_region(*p["b"]), cmp_year=LATEST_YEAR)
    st.session_state["_toast"] = (":material/account_balance:", "지자체 벤치마크 — 서울 강남구 vs 전남 나주시를 비교합니다.")


def _driver() -> None:
    ui.goto("qna", faq_chip="#75세 적성검사", faq_query="", faq_stages=[], faq_orgs=[], faq_crawl="all", faq_page=1)
    st.session_state["_toast"] = (":material/directions_car:", "고령 운전자 — 75세 적성검사 관련 Q&A를 모았어요.")


def _researcher() -> None:
    ui.goto("trend")


with st.sidebar:
    st.html('<div class="sd-side-title">빠른 시작 · 어떤 분이세요?</div>')
    st.button("보호자 빠른 진단", icon=":material/family_restroom:", on_click=_guardian, width="stretch", type="primary" if current.url_path == PAGES["diagnose"].url_path else "secondary",
              help="부모님이 사시는 지역(예시: 경북 의성군)의 위험유형과 맞춤 안내를 바로 봅니다.")
    st.button("지자체 벤치마크", icon=":material/account_balance:", on_click=_government, width="stretch", type="primary" if current.url_path == PAGES["compare"].url_path else "secondary",
              help="서울 강남구 vs 전남 나주시 — 6대 지표와 6개년 추이를 나란히 비교합니다.")
    st.button("연구·정책 분석", icon=":material/query_stats:", on_click=_researcher, width="stretch", type="primary" if current.url_path == PAGES["trend"].url_path else "secondary",
              help="4사분면 위험지도와 6개년 급상승 지역을 봅니다.")
    st.button("고령 운전자 Q&A", icon=":material/directions_car:", on_click=_driver, width="stretch", type="primary" if current.url_path == PAGES["qna"].url_path else "secondary",
              help="75세 적성검사·치매진단서·면허 자진반납 등 공공·제조사 Q&A를 모아 봅니다.")
    st.divider()
    st.toggle(":material/text_increase: 큰 글씨 모드", key=big_key, on_change=big_sync, help="글자와 차트 글씨를 크게 키웁니다.")
    st.divider()

    info = store.source_info()
    if info["source"] == "MySQL":
        led, title = "#3AA68F", "MySQL 연결됨"
    elif info["fallback_reason"]:
        led, title = "#E8A030", "CSV 모드 (MySQL 연결 실패 → 자동 전환)"
    else:
        led, title = "#7C8899", "CSV 모드 (MySQL 미설정)"
    st.html(f'<div class="sd-side-title">데이터 소스</div>'
            f'<div class="sd-status"><span class="sd-led" style="background:{led}"></span>'
            f'<div><b style="color:#1B2430">{ui.esc(title)}</b><br>{ui.esc(info["detail"])}<br>'
            f'<span style="color:#7C8899">로딩 {info["load_sec"]:.1f}초 · 캐시 사용</span></div></div>')
    if info["fallback_reason"]:
        with st.expander("연결 실패 사유"):
            st.caption(info["fallback_reason"])
    st.html('<div class="sd-foot" style="margin-top:14px">출처: 도로교통공단 · 행정안전부(KOSIS) · 국토교통부 · '
            '경찰청 면허통계 · 한국교통안전공단 · 자동차365 · 현대자동차 · 기아 FAQ<br>'
            '분석 범위: 전국 229개 시군구 × 2020–2025</div>')

toast = st.session_state.pop("_toast", None)
if toast:
    st.toast(toast[1], icon=toast[0], duration="long")

current.run()
