"""Streamlit 캐시 계층 — 저장소(MySQL/CSV)·지도·분석 결과를 한 번만 계산해 공유한다.

cache_resource 로 받은 DataFrame은 모든 세션이 공유하므로 화면 코드에서 직접 수정하지 말 것
(필요하면 .copy() 후 가공).
"""
from __future__ import annotations

import time
from typing import Any

import pandas as pd
import streamlit as st

from registrations import analytics
from common import integrity
from common import repository
from common.constants import RISK_ORDER
from common.geo import load_region_geojson
from faq.search import add_search_text


def _secrets() -> dict[str, Any] | None:
    """secrets.toml이 없으면 Streamlit이 예외를 던지므로 조용히 None."""
    try:
        if "mysql" in st.secrets:
            return {"mysql": dict(st.secrets["mysql"])}
    except Exception:
        pass
    return None


@st.cache_resource(show_spinner="데이터 저장소에 연결하는 중…")
def _repo_bundle():
    t0 = time.perf_counter()
    repo, reason = repository.open_repository(_secrets())
    return {"repo": repo, "fallback_reason": reason, "load_sec": time.perf_counter() - t0}


def repo():
    return _repo_bundle()["repo"]


def source_info() -> dict[str, Any]:
    b = _repo_bundle()
    r = b["repo"]
    return {"source": r.source, "detail": r.detail, "fallback_reason": b["fallback_reason"], "load_sec": b["load_sec"]}


def view() -> pd.DataFrame:
    return repo().view()


def table(name: str) -> pd.DataFrame:
    return repo().table(name)


# ── 지역 목록 ────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def regions() -> pd.DataFrame:
    sm = table("sigungu_master")
    sido = table("sido_master")
    d = sm.merge(sido[["sido_code", "sido_name", "sido_short", "sido_type", "sort_order"]], on="sido_code")
    d = d.sort_values(["sort_order", "sigungu_name"]).reset_index(drop=True)
    d["is_metro"] = d["sido_type"].isin(["특별시", "광역시", "특별자치시"])
    return d


@st.cache_data(show_spinner=False)
def region_names() -> dict[str, str]:
    r = regions()
    return dict(zip(r["region_code"], r["display_name"]))


def find_region(sido_short: str, name: str) -> str:
    r = regions()
    hit = r[(r["sido_short"] == sido_short) & (r["sigungu_name"] == name)]
    if hit.empty:
        raise KeyError(f"{sido_short} {name}")
    return str(hit["region_code"].iloc[0])


# ── 분석 결과 ────────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def national() -> pd.DataFrame:
    return analytics.national_by_year(view(), table("sido_elderly_license"))


@st.cache_data(show_spinner=False)
def snapshot(year: int) -> pd.DataFrame:
    return analytics.year_snapshot(view(), int(year))


@st.cache_data(show_spinner=False)
def six_year_average() -> tuple[pd.DataFrame, float, float]:
    """2020–2025 6년 평균 (6년 합계 기준) — 시군구별 값과 전국 평균 (1,000명당 사고, 치사율).

    해마다 바뀌는 전국 평균 대신 6년 전체를 한 번에 보는 4사분면용.
    """
    v = view()
    keys = ["region_code", "display_name"]
    g = v.groupby(keys, as_index=False)[["pop65", "elderly_accidents", "elderly_deaths"]].sum()
    g["acc_per_1k_pop65"] = g["elderly_accidents"] / g["pop65"] * 1000
    g["fatality_rate"] = (g["elderly_deaths"] / g["elderly_accidents"] * 100).where(g["elderly_accidents"] > 0)
    years = v["year"].nunique()
    g["avg_accidents"] = g["elderly_accidents"] / years
    tot = g[["pop65", "elderly_accidents", "elderly_deaths"]].sum()
    nat_x = float(tot["elderly_accidents"] / tot["pop65"] * 1000)
    nat_y = float(tot["elderly_deaths"] / tot["elderly_accidents"] * 100)
    return g, nat_x, nat_y


@st.cache_data(show_spinner=False)
def series(region_code: str) -> pd.DataFrame:
    return analytics.region_series(view(), region_code)


@st.cache_data(show_spinner=False)
def changes(start: int, end: int) -> pd.DataFrame:
    return repo().lagged_change(int(start), int(end))


@st.cache_data(show_spinner=False)
def recommend(region_code: str, year: int, n1: int = 3, n2: int = 2) -> pd.DataFrame:
    return repo().recommend_faq(region_code, int(year), n1, n2)


@st.cache_data(show_spinner=False)
def risk_counts(year: int) -> dict[str, int]:
    return analytics.risk_counts(snapshot(year))


@st.cache_data(show_spinner=False)
def risk_matrix() -> pd.DataFrame:
    """연도 × 위험유형 지역 수 (홈·추이 화면)."""
    v = view()
    m = v.groupby(["year", "risk_type_code"]).size().unstack(fill_value=0)
    return m.reindex(columns=RISK_ORDER, fill_value=0)


@st.cache_data(show_spinner=False)
def streak(metric: str, end: int) -> pd.Series:
    return analytics.increase_streak(view(), metric, int(end))


@st.cache_data(show_spinner=False)
def faq() -> pd.DataFrame:
    f = table("faq_items").copy()
    stages = table("faq_stages")[["stage_code", "stage_name", "stage_short", "stage_icon", "sort_order"]]
    f = f.merge(stages, on="stage_code", how="left")
    return add_search_text(f)


# ── 지도 ────────────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner="지도 경계(229개 시군구)를 준비하는 중…")
def geo() -> dict:
    r = regions()
    lookup = {(row.sido_name, row.sigungu_name): row.region_code for row in r.itertuples()}
    return load_region_geojson(lookup, dict(zip(r["region_code"], r["display_name"])))


# ── 정합성 검증 ──────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner="데이터 정합성을 검증하는 중…")
def integrity_report() -> dict[str, Any]:
    t0 = time.perf_counter()
    r = repo()
    csv_repo = r if r.source == "CSV" else repository.CsvRepository()
    checks = integrity.run_checks(csv_repo.bundle, csv_repo.view(), geo()["meta"])
    checks += integrity.sql_parity(csv_repo.tables, csv_repo.view(), repository.named_queries())
    if r.source == "MySQL":
        checks += integrity.mysql_vs_csv(r.view(), csv_repo.view())
    return {"checks": checks, "sec": time.perf_counter() - t0, "audit": csv_repo.bundle.audit}
