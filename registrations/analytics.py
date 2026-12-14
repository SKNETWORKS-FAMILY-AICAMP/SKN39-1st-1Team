"""v_district_safety 뷰와 같은 결과를 pandas로 계산하고, 화면에서 쓰는 파생 분석을 제공한다.

SQL 뷰(sql/02_view.sql)와 컬럼명·계산식·위험유형 판정 순서를 1:1로 맞췄다.
  - 0 나누기: NULLIF와 같이 분모 0 → NaN(NULL)
  - 위험유형: 반올림 전 값으로 판정, 반올림은 MySQL ROUND와 같은 half-up
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common.constants import RATE_METRICS, RISK_ORDER

VIEW_COLUMNS = [
    "region_code", "sido_code", "sido_name", "sido_short", "sido_type", "sigungu_name", "admin_unit", "display_name",
    "year", "pop65", "total_vehicles", "all_accidents", "elderly_accidents", "elderly_deaths", "elderly_injuries",
    "acc_per_1k_pop65", "acc_per_10k_cars", "fatality_rate", "elderly_acc_share",
    "nat_acc_per_1k_pop65", "nat_fatality_rate", "risk_type_code", "risk_label", "risk_icon",
]
RISK_SEVERITY = {"R4_STABLE": 0, "R3_FREQ": 1, "R2_FATAL": 2, "R1_COMPLEX": 3}


def _ratio(num: pd.Series, den: pd.Series, scale: float) -> pd.Series:
    den = den.astype(float)
    return num.astype(float) * scale / den.where(den != 0)


def _round_half_up(s: pd.Series, n: int) -> pd.Series:
    f = 10.0 ** n
    return np.floor(s * f + 0.5) / f


def build_district_safety(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    sido = tables["sido_master"][["sido_code", "sido_name", "sido_short", "sido_type"]]
    v = (tables["sigungu_master"].merge(sido, on="sido_code")
         .merge(tables["district_pop_vehicle"], on="region_code")
         .merge(tables["district_accidents"], on=["region_code", "year"]))
    r_1k = _ratio(v["elderly_accidents"], v["pop65"], 1000)
    r_10k = _ratio(v["elderly_accidents"], v["total_vehicles"], 10000)
    r_fat = _ratio(v["elderly_deaths"], v["elderly_accidents"], 100)
    r_share = _ratio(v["elderly_accidents"], v["all_accidents"], 100)
    g = v.groupby("year")
    nat_1k = _ratio(g["elderly_accidents"].sum(), g["pop65"].sum(), 1000)
    nat_fat = _ratio(g["elderly_deaths"].sum(), g["elderly_accidents"].sum(), 100)
    n1k, nfat = v["year"].map(nat_1k), v["year"].map(nat_fat)
    hi_f, lo_f = r_1k >= n1k, r_1k < n1k
    hi_d = r_fat.fillna(0) >= nfat
    v["risk_type_code"] = np.select([hi_f & hi_d, lo_f & hi_d, hi_f], ["R1_COMPLEX", "R2_FATAL", "R3_FREQ"], "R4_STABLE")
    v["acc_per_1k_pop65"] = _round_half_up(r_1k, 3)
    v["acc_per_10k_cars"] = _round_half_up(r_10k, 3)
    v["fatality_rate"] = _round_half_up(r_fat, 2)
    v["elderly_acc_share"] = _round_half_up(r_share, 2)
    v["nat_acc_per_1k_pop65"] = _round_half_up(n1k, 3)
    v["nat_fatality_rate"] = _round_half_up(nfat, 2)
    # 뷰의 LEFT JOIN risk_types 와 같다 (이름·아이콘은 테이블에서)
    v = v.merge(tables["risk_types"][["risk_type_code", "risk_label", "risk_icon"]], on="risk_type_code", how="left")
    return v[VIEW_COLUMNS].sort_values(["year", "region_code"]).reset_index(drop=True)


def normalize_view(df: pd.DataFrame) -> pd.DataFrame:
    """MySQL/CSV 어느 쪽에서 왔든 dtype을 맞춘다 (Decimal → float, 코드 → str)."""
    df = df.copy()
    for c in ["region_code", "sido_code", "sido_name", "sido_short", "sido_type", "sigungu_name", "admin_unit",
              "display_name", "risk_type_code", "risk_label", "risk_icon"]:
        if c in df:
            df[c] = df[c].astype(str)
    for c in ["year", "pop65", "total_vehicles", "all_accidents", "elderly_accidents", "elderly_deaths", "elderly_injuries"]:
        if c in df:
            df[c] = pd.to_numeric(df[c]).astype("int64")
    for c in ["acc_per_1k_pop65", "acc_per_10k_cars", "fatality_rate", "elderly_acc_share", "nat_acc_per_1k_pop65", "nat_fatality_rate"]:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 전국 요약 (Hero KPI)
# ─────────────────────────────────────────────────────────────────────────────
def national_by_year(view: pd.DataFrame, sido_license: pd.DataFrame) -> pd.DataFrame:
    g = view.groupby("year").agg(
        pop65=("pop65", "sum"), total_vehicles=("total_vehicles", "sum"), all_accidents=("all_accidents", "sum"),
        elderly_accidents=("elderly_accidents", "sum"), elderly_deaths=("elderly_deaths", "sum"),
        elderly_injuries=("elderly_injuries", "sum"),
        acc_per_1k_pop65=("nat_acc_per_1k_pop65", "first"), fatality_rate=("nat_fatality_rate", "first"))
    lic = sido_license.groupby("year")[["total_license", "license65", "license75"]].sum()  # 17개 시도 합 = 전국
    out = g.join(lic)
    out["license65_ratio"] = out["license65"] * 100 / out["total_license"]
    out["elderly_acc_share"] = out["elderly_accidents"] * 100 / out["all_accidents"]
    out["acc_per_10k_cars"] = out["elderly_accidents"] * 10000 / out["total_vehicles"]
    return out.reset_index()


# ─────────────────────────────────────────────────────────────────────────────
# 연도별 스냅샷 + 순위
# ─────────────────────────────────────────────────────────────────────────────
def year_snapshot(view: pd.DataFrame, year: int) -> pd.DataFrame:
    d = view[view["year"] == year].copy()
    n = len(d)
    for m in RATE_METRICS + ["elderly_accidents", "elderly_deaths", "pop65"]:
        d[f"rank_{m}"] = d[m].rank(ascending=False, method="min").astype("Int64")
        d[f"pct_{m}"] = (d[m].rank(pct=True, method="average") * 100).round(1)
    d.attrs["n"] = n
    return d


def region_series(view: pd.DataFrame, region_code: str) -> pd.DataFrame:
    return view[view["region_code"] == region_code].sort_values("year")


# ─────────────────────────────────────────────────────────────────────────────
# 맞춤 FAQ 추천 (v_district_safety ⋈ risk_stage_map ⋈ faq_stages ⋈ faq_items)
# ─────────────────────────────────────────────────────────────────────────────
def recommend_faq(view: pd.DataFrame, risk_map: pd.DataFrame, stages: pd.DataFrame, faq: pd.DataFrame,
                  region_code: str, year: int, per_priority: dict[int, int] | None = None) -> pd.DataFrame:
    per_priority = per_priority or {1: 3, 2: 2}
    row = view[(view["region_code"] == region_code) & (view["year"] == year)]
    if row.empty:
        return faq.head(0)
    risk = row["risk_type_code"].iloc[0]
    j = (risk_map[risk_map["risk_type_code"] == risk]
         .merge(stages[["stage_code", "stage_name", "stage_icon"]], on="stage_code")
         .merge(faq[faq["is_core"] == 1], on="stage_code"))
    j = j.sort_values(["recommend_priority", "priority_score", "faq_id"], ascending=[True, False, True])
    j["rn"] = j.groupby("recommend_priority").cumcount() + 1
    j = j[j["rn"] <= j["recommend_priority"].map(per_priority).fillna(0)]
    return j.reset_index(drop=True)


# ─────────────────────────────────────────────────────────────────────────────
# 위험도 급상승 (LAG 윈도우 함수와 같은 로직)
# ─────────────────────────────────────────────────────────────────────────────
def lagged_change(view: pd.DataFrame, start: int, end: int) -> pd.DataFrame:
    """LAG(x, end-start) OVER (PARTITION BY region_code ORDER BY year) 와 동일."""
    gap = end - start
    d = view.sort_values(["region_code", "year"]).copy()
    grp = d.groupby("region_code")
    for col, new in [("acc_per_1k_pop65", "prev_acc_per_1k"), ("fatality_rate", "prev_fatality"),
                     ("elderly_accidents", "prev_accidents"), ("risk_type_code", "prev_risk")]:
        d[new] = grp[col].shift(gap)
    d = d[(d["year"] == end) & d["prev_accidents"].notna()].copy()
    d["prev_accidents"] = d["prev_accidents"].astype(int)
    d["delta_acc_per_1k"] = d["acc_per_1k_pop65"] - d["prev_acc_per_1k"]
    d["delta_fatality"] = d["fatality_rate"] - d["prev_fatality"]
    return d


def surge_top(changes: pd.DataFrame, metric: str, min_acc: int, top: int = 10) -> pd.DataFrame:
    col = "delta_acc_per_1k" if metric == "acc_per_1k_pop65" else "delta_fatality"
    d = changes[(changes["elderly_accidents"] >= min_acc) & (changes["prev_accidents"] >= min_acc)]
    return d.sort_values([col, "region_code"], ascending=[False, True]).head(top)


def risk_transitions(changes: pd.DataFrame) -> pd.DataFrame:
    d = changes.copy()
    d["sev_now"] = d["risk_type_code"].map(RISK_SEVERITY)
    d["sev_prev"] = d["prev_risk"].map(RISK_SEVERITY)
    return d[d["sev_now"] > d["sev_prev"]].sort_values(["sev_now", "delta_acc_per_1k"], ascending=[False, False])


def increase_streak(view: pd.DataFrame, metric: str, end: int) -> pd.Series:
    """end 연도까지 metric이 전년 대비(LAG 1) 연속으로 증가한 햇수."""
    d = view[view["year"] <= end].sort_values(["region_code", "year"])
    up = d.groupby("region_code")[metric].diff() > 0
    d = d.assign(up=up)

    def streak(s: pd.Series) -> int:
        n = 0
        for v in reversed(s.tolist()):
            if not v:
                break
            n += 1
        return n

    return d.groupby("region_code")["up"].apply(streak)


def risk_counts(snapshot: pd.DataFrame) -> dict[str, int]:
    vc = snapshot["risk_type_code"].value_counts()
    return {k: int(vc.get(k, 0)) for k in RISK_ORDER}
