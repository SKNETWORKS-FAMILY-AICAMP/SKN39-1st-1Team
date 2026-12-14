"""④ 면허·차량·반납 통합 Q&A — 상황 태그 · 5단계/기관/수집방식 필터 · 키워드 검색 · 마스킹 답변."""
from __future__ import annotations

import math
import re

import pandas as pd
import streamlit as st

from ui import charts
from ui import store
from ui import components as ui
from common.constants import ORG_ORDER, QUICK_CHIPS, STAGE_ORDER, STAGES
from faq.search import search_faq

PAGE_SIZE = 10
CRAWL_OPTIONS = {"all": "전체", "BS4": "공공 · BS4", "Selenium": "제조사 · Selenium"}


def _sync_and_reset(wkey: str, ckey: str):
    def cb() -> None:
        st.session_state[f"ctx::{ckey}"] = st.session_state[wkey]
        ui.set_ctx(faq_page=1)
    return cb


def _move_page(step: int, pages: int) -> None:
    ui.set_ctx(faq_page=min(max(int(ui.ctx("faq_page", 1) or 1) + step, 1), pages))


def _pager(page: int, pages: int, where: str) -> None:
    if pages <= 1:
        return
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center", gap="small",
                      key=f"pager_{where}"):
        st.button("이전", icon=":material/chevron_left:", on_click=_move_page, args=(-1, pages), disabled=page <= 1,
                  key=f"prev_{where}")
        st.html(f'<div style="font-weight:700;color:#1B2430;padding:0 6px;font-variant-numeric:tabular-nums">'
                f'{page} / {pages} 쪽</div>', width="content")
        st.button("다음", icon=":material/chevron_right:", icon_position="right", on_click=_move_page,
                  args=(1, pages), disabled=page >= pages, key=f"next_{where}")


def _clear_filters() -> None:
    ui.set_ctx(faq_chip=None, faq_stages=[], faq_orgs=[], faq_crawl="all", faq_query="", faq_core=True, faq_page=1)


def render() -> None:
    f = store.faq()
    ui.hero("면허·차량·반납 통합 Q&A",
            "도로교통공단 · 한국교통안전공단 · 자동차365(공공, BeautifulSoup 수집)와 현대자동차 · 기아(제조사, Selenium 수집)의 "
            f"FAQ <b>{len(f)}건</b>을 5단계 안전 대응 흐름으로 정리했습니다. 연락처·이메일은 모두 마스킹되어 있습니다.",
            eyebrow="④ 공공 + 제조사 FAQ", icon="forum")

    chip_k, chip_cb = ui.bind("faq_chip", None, [None] + list(QUICK_CHIPS))
    st_k, _ = ui.bind("faq_stages", [], STAGE_ORDER)
    org_k, _ = ui.bind("faq_orgs", [], ORG_ORDER)
    cr_k, _ = ui.bind("faq_crawl", "all", list(CRAWL_OPTIONS))
    q_k, _ = ui.bind("faq_query", "")
    core_k, _ = ui.bind("faq_core", True)

    with st.container(border=True, key="card_faq_filters"):
        st.pills(":material/sell: 상황별 빠른 태그", list(QUICK_CHIPS), key=chip_k, on_change=_sync_and_reset(chip_k, "faq_chip"),
                 help="자주 찾는 상황을 한 번에 — 다시 누르면 해제됩니다.")
        st.pills(":material/route: 5단계 안전 대응", STAGE_ORDER, selection_mode="multi", key=st_k,
                 on_change=_sync_and_reset(st_k, "faq_stages"),
                 format_func=lambda s: f":material/{STAGES[s]['mi']}: {s} {STAGES[s]['short']}")
        c1, c2, c3 = st.columns([1.3, 1.25, 1.2], vertical_alignment="bottom")
        with c1:
            st.text_input(":material/search: 키워드 검색", key=q_k, on_change=_sync_and_reset(q_k, "faq_query"),
                          placeholder="예: 치매, 반납 혜택, 타이어, 블랙박스", help="여러 단어는 띄어쓰기 — 모두 포함된 글만 보여줍니다.")
        with c2:
            st.multiselect(":material/apartment: 기관", ORG_ORDER, key=org_k, on_change=_sync_and_reset(org_k, "faq_orgs"),
                           placeholder="전체 기관")
        with c3:
            st.segmented_control("수집 방식", list(CRAWL_OPTIONS), format_func=CRAWL_OPTIONS.get, key=cr_k,
                                 on_change=_sync_and_reset(cr_k, "faq_crawl"), required=True)
        c4, c5 = st.columns([1, 1], vertical_alignment="center")
        with c4:
            st.toggle("고령운전 핵심 Q&A만 보기", key=core_k, on_change=_sync_and_reset(core_k, "faq_core"),
                      help="프린터 오류·사업자 전용 절차처럼 고령 운전자와 관계가 먼 글을 숨깁니다. 끄면 전체 245건.")
        with c5:
            st.button("필터 초기화", on_click=_clear_filters, icon=":material/restart_alt:", key="faq_clear")

    chip, stages, orgs = ui.ctx("faq_chip"), ui.ctx("faq_stages") or [], ui.ctx("faq_orgs") or []
    crawl, query, core = ui.ctx("faq_crawl"), (ui.ctx("faq_query") or "").strip(), bool(ui.ctx("faq_core"))
    d = search_faq(f, chip=chip, stages=stages, orgs=orgs, crawl=crawl, query=query, core_only=core)

    # ── 요약 통계 ───────────────────────────────────────────────────────
    st.space("small")
    s1, s2, s3 = st.columns([0.8, 1.2, 1.2], gap="medium")
    with s1, st.container(border=True, key="card_faq_count"):
        st.metric("조건에 맞는 Q&A", f"{len(d):,}건", border=False,
                  help="중복 7건을 제거한 245건 중 현재 필터 조건에 맞는 글 수")
        pub = int((d["crawl_type"] == "BS4").sum())
        st.html(f'<div class="sd-smallnote">공공 {pub}건 · 제조사 {len(d) - pub}건<br>'
                f'전체 {len(f)}건 (원본 252건 − 중복 7건) · 핵심 {int(f["is_core"].sum())}건</div>')
    with s2, st.container(border=True, key="card_faq_stage"):
        st.html('<div class="sd-smallnote" style="font-weight:700;color:#1B2430">단계별 건수</div>')
        vc = d["stage_code"].value_counts()
        st.plotly_chart(charts.simple_hbars([f"{s} {STAGES[s]['short']}" for s in STAGE_ORDER],
                                            [int(vc.get(s, 0)) for s in STAGE_ORDER], height=190),
                        width="stretch", theme=None, config={"displayModeBar": False}, key="faq_stage_chart")
    with s3, st.container(border=True, key="card_faq_org"):
        st.html('<div class="sd-smallnote" style="font-weight:700;color:#1B2430">기관별 건수</div>')
        vc = d["company"].value_counts()
        st.plotly_chart(charts.simple_hbars(ORG_ORDER, [int(vc.get(o, 0)) for o in ORG_ORDER], height=190),
                        width="stretch", theme=None, config={"displayModeBar": False}, key="faq_org_chart")

    # ── 목록 ───────────────────────────────────────────────────────────
    st.space("small")
    terms = query.split()
    if chip:
        found = set()
        pat = re.compile(QUICK_CHIPS[chip], re.I)
        for text in (d["question"] + " " + d["answer_masked"]).head(60):
            found.update(m.group(0) for m in pat.finditer(text))
        terms += sorted(found, key=len, reverse=True)
    if d.empty:
        st.info("조건에 맞는 Q&A가 없어요. 태그나 키워드를 줄이거나 ‘핵심 Q&A만 보기’를 꺼 보세요.", icon=":material/search_off:")
        return
    pages = max(1, math.ceil(len(d) / PAGE_SIZE))
    page = min(max(int(ui.ctx("faq_page", 1) or 1), 1), pages)
    ui.set_ctx(faq_page=page)
    head_l, head_r = st.columns([1.4, 1], vertical_alignment="bottom")
    with head_l:
        active = []
        if chip:
            active.append(chip)
        active += [f"{s} {STAGES[s]['short']}" for s in stages]
        active += orgs
        if crawl != "all":
            active.append(CRAWL_OPTIONS[crawl])
        if query:
            active.append(f"“{query}”")
        label = " · ".join(active) if active else "전체"
        ui.section(f"검색 결과 {len(d):,}건", f"조건: {ui.esc(label)} — 질문을 누르면 답변이 펼쳐집니다.")
    with head_r:
        _pager(page, pages, "top")
    chunk = d.iloc[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    current_stage = None
    for _, row in chunk.iterrows():
        if row["stage_code"] != current_stage:
            current_stage = row["stage_code"]
            s = STAGES[current_stage]
            st.html(f'<div style="margin:12px 0 4px 0;font-weight:750;color:#1F3A5F">{ui.mi(s["mi"])} {current_stage} · '
                    f'{ui.esc(s["name"])} <span class="sd-smallnote" style="font-weight:500">— {ui.esc(s["desc"])}</span></div>')
        ui.faq_card(row, terms=terms, key=f"faq_{row['faq_id']}")
    st.space("small")
    ui.source_note(f"{(page - 1) * PAGE_SIZE + 1}–{min(page * PAGE_SIZE, len(d))}번째 / {len(d)}건 · "
                   "답변 원문은 각 기관 FAQ에서 수집 · 전화번호·이메일은 [연락처 마스킹]/[이메일 마스킹] 처리")
