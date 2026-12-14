"""FAQ 검색 — 화면(ui/views/faq.py)과 분리된 순수 pandas 검색 로직.

입력 표는 `faq_items` + `faq_stages` 를 합친 것이며, `add_search_text()`가 만든
소문자 검색용 열(search_text)을 사용합니다. Streamlit 없이도 호출할 수 있어 테스트·노트북에서 재사용할 수 있습니다.
"""
from __future__ import annotations

import re

import pandas as pd

from common.constants import QUICK_CHIPS, STAGE_ORDER


def add_search_text(faq: pd.DataFrame) -> pd.DataFrame:
    """질문·답변·카테고리·태그를 합친 소문자 검색 열을 붙인다."""
    out = faq.copy()
    out["search_text"] = (out["question"].fillna("") + " " + out["answer_masked"].fillna("") + " "
                          + out["category"].fillna("") + " " + out["tags"].fillna("")).str.lower()
    return out


def search_faq(faq: pd.DataFrame, *, chip: str | None = None, stages: list[str] | None = None,
               orgs: list[str] | None = None, crawl: str = "all", query: str = "",
               core_only: bool = True) -> pd.DataFrame:
    """조건에 맞는 FAQ를 '5단계 순서 → 중요도 → ID' 순으로 돌려준다.

    chip      상황 태그 이름 (QUICK_CHIPS 의 키)  · stages  S1~S5 코드 목록
    orgs      기관명 목록                          · crawl   'all' | 'BS4' | 'Selenium'
    query     띄어쓰기로 구분한 단어가 모두 들어간 글만 · core_only  고령운전 핵심 글만
    """
    d = faq
    if core_only:
        d = d[d["is_core"] == 1]
    if stages:
        d = d[d["stage_code"].isin(stages)]
    if orgs:
        d = d[d["company"].isin(orgs)]
    if crawl != "all":
        d = d[d["crawl_type"] == crawl]
    if chip:
        d = d[d["search_text"].str.contains(QUICK_CHIPS[chip], regex=True, flags=re.I)]
    for term in query.lower().split():
        d = d[d["search_text"].str.contains(re.escape(term), regex=True)]
    order = {s: i for i, s in enumerate(STAGE_ORDER)}
    d = d.assign(_o=d["stage_code"].map(order))
    return d.sort_values(["_o", "priority_score", "faq_id"], ascending=[True, False, True]).drop(columns="_o")
