"""Phase 1 전처리 → MySQL 10개 테이블과 1:1로 같은 DataFrame을 만든다.

CSV 폴백 모드와 MySQL 적재 스크립트(common/load_mysql.py)가 이 모듈을 공유하므로
두 모드의 숫자가 항상 같습니다.

보정 규칙 (명세서 3장 + 실데이터 검증 중 추가로 확인한 사항)
  ① 군위군: 사고 원본의 1912(경북) → 2235(대구)로 통일.
     ※ 2023년은 편입(7월 1일) 전후로 1912(17건)·2235(28건) 두 행에 나뉘어 있어
        코드만 바꾸면 1,375행이 된다 → (연도, 코드)로 합산해 1,374행 · 정제본 45건과 일치시킨다.
  ② 고령운전사고(사망·부상) + 전체사고 건수를 (연도, 보정 코드)로 결합
  ③ GeoJSON 250 → 229 (common/geo.py)
  ④ 시도 '전국' 행은 테이블에서 제외하고, 별도로 17개 시도 합계와 일치하는지 검산
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import pandas as pd

from common import paths
from common.constants import RISK_ORDER, RISK_STAGE_MAP, RISK_TYPES, SIDO_ROWS, STAGES, STAGE_ORDER
from faq.preprocess import build_faq_items
from common.geo import normalize_feature_name

GUNWI_OLD, GUNWI_NEW = 1912, 2235
TABLE_ORDER = [  # FK 의존성 적재 순서 (Phase 2 → Phase 3)
    "sido_master", "sigungu_master", "risk_types", "faq_stages", "risk_stage_map",
    "district_pop_vehicle", "district_accidents", "sido_elderly_license", "sido_owner_age_reg", "faq_items",
]
# 기준(시드) 테이블 — 값은 common/constants.py 한 곳에서 정하고, sql/01_schema.sql 의 SEED 블록은
# python -m common.seed_sql --write 로 여기서 생성한다. MySQL에는 SQL 시드로 들어가고 적재기는 값이 같은지만 검증.
SEED_TABLES = ["sido_master", "risk_types", "faq_stages", "risk_stage_map"]
DATA_TABLES = [t for t in TABLE_ORDER if t not in SEED_TABLES]


@dataclass
class Bundle:
    tables: dict[str, pd.DataFrame]
    audit: dict = field(default_factory=dict)
    national_rows: dict[str, pd.DataFrame] = field(default_factory=dict)


def _read_csv(path, **kw) -> pd.DataFrame:
    return pd.read_csv(path, encoding=kw.pop("encoding", "utf-8-sig"), **kw)


def build_sido_master() -> pd.DataFrame:
    rows = [{"sido_code": c, "sido_name": n, "sido_short": s, "sido_type": t, "geo_prefix": g, "sort_order": i + 1}
            for i, (c, g, n, s, t) in enumerate(SIDO_ROWS)]
    return pd.DataFrame(rows)


def build_risk_types() -> pd.DataFrame:
    rows = [{"risk_type_code": c, "risk_label": RISK_TYPES[c]["label"], "risk_axis": RISK_TYPES[c]["axis"],
             "risk_icon": RISK_TYPES[c]["icon"], "color_hex": RISK_TYPES[c]["color"],
             "risk_summary": RISK_TYPES[c]["summary"], "sort_order": i + 1}
            for i, c in enumerate(RISK_ORDER)]
    return pd.DataFrame(rows)


def build_faq_stages() -> pd.DataFrame:
    return pd.DataFrame([{"stage_code": s, "stage_name": STAGES[s]["name"], "stage_short": STAGES[s]["short"],
                          "stage_icon": STAGES[s]["icon"], "stage_desc": STAGES[s]["desc"], "sort_order": i + 1}
                         for i, s in enumerate(STAGE_ORDER)])


def build_risk_stage_map() -> pd.DataFrame:
    return pd.DataFrame(RISK_STAGE_MAP, columns=["risk_type_code", "stage_code", "recommend_priority"])


def build_seed_tables() -> dict[str, pd.DataFrame]:
    """SQL 시드와 CSV 모드가 함께 쓰는 기준 테이블 4개 (constants.py → DataFrame)."""
    return {"sido_master": build_sido_master(), "risk_types": build_risk_types(),
            "faq_stages": build_faq_stages(), "risk_stage_map": build_risk_stage_map()}


def _load_sigungu_base() -> pd.DataFrame:
    base = _read_csv(paths.F_SIGUNGU)
    base = base.rename(columns={
        "연도": "year", "공단_표준지역코드": "region_code", "시도": "sido_name", "시군구": "sigungu_name",
        "65세이상_주민등록인구수": "pop65", "전체_자동차_등록대수": "total_vehicles",
        "65세이상_운전자_사고건수": "elderly_accidents_clean", "65세이상_주민_천명당_사고건수": "acc_per_1k_clean",
    })
    base["region_code"] = base["region_code"].astype(int).astype(str)
    return base


def _geojson_keys(lookup: dict[tuple[str, str], str]) -> dict[str, str]:
    """region_code → 원본 GeoJSON code 목록('+' 연결). 250→229 매핑을 DB에 남겨 추적 가능하게 한다."""
    try:
        raw = json.loads(paths.F_GEOJSON.read_text(encoding="utf-8"))
    except OSError:
        return {}
    keys: dict[str, list[str]] = {}
    for f in raw["features"]:
        p = f["properties"]
        rc = lookup.get(normalize_feature_name(p["code"], p["name"]))
        if rc:
            keys.setdefault(rc, []).append(p["code"])
    return {rc: "+".join(sorted(v)) for rc, v in keys.items()}


def build_bundle() -> Bundle:
    audit: dict = {}
    sido = build_sido_master()
    name_to_code = dict(zip(sido["sido_name"], sido["sido_code"]))
    short = dict(zip(sido["sido_name"], sido["sido_short"]))

    # ── 시군구 마스터 ────────────────────────────────────────────────────────
    base = _load_sigungu_base()
    master = base.drop_duplicates("region_code")[["region_code", "sido_name", "sigungu_name"]].copy()
    master["sido_code"] = master["sido_name"].map(name_to_code)
    master["admin_unit"] = master["sigungu_name"].str[-1]
    sshort = master["sido_name"].map(short)
    # 세종특별자치시처럼 시군구명이 시도명을 이미 담고 있으면 그대로 (세종 세종특별자치시 ✗)
    master["display_name"] = [sg if sg.startswith(sh) else f"{sh} {sg}"
                              for sh, sg in zip(sshort, master["sigungu_name"])]
    lookup = {(r.sido_name, r.sigungu_name): r.region_code for r in master.itertuples()}
    master["geojson_key"] = master["region_code"].map(_geojson_keys(lookup))
    sort = sido.set_index("sido_code")["sort_order"]
    master = master.assign(_s=master["sido_code"].map(sort)).sort_values(["_s", "sigungu_name"]).drop(columns="_s")
    sigungu_master = master[["region_code", "sido_code", "sigungu_name", "admin_unit", "display_name", "geojson_key"]].reset_index(drop=True)
    audit["sigungu_count"] = len(sigungu_master)
    audit["sido_unmapped"] = sorted(master.loc[master["sido_code"].isna(), "sido_name"].unique().tolist())

    # ── 인구·차량 ───────────────────────────────────────────────────────────
    pop_vehicle = base[["region_code", "year", "pop65", "total_vehicles"]].copy()

    # ── 사고 (군위군 보정 + 2023 분할 합산) ──────────────────────────────────
    acc = _read_csv(paths.F_ACCIDENT, encoding="cp949")
    acc = acc[acc["연도"].between(base["year"].min(), base["year"].max())].copy()
    gunwi_split = acc[(acc["대상사고 구분명"] == "고령운전사고") & (acc["법정동코드"].isin([GUNWI_OLD, GUNWI_NEW]))]
    audit["gunwi_raw_rows"] = gunwi_split[["연도", "법정동코드", "사고건수", "사망자수"]].sort_values(["연도", "법정동코드"]).to_dict("records")
    acc["code"] = acc["법정동코드"].replace({GUNWI_OLD: GUNWI_NEW}).astype(str)
    kinds = acc["대상사고 구분명"]
    eld = (acc[kinds == "고령운전사고"].groupby(["연도", "code"], as_index=False)[["사고건수", "사망자수", "부상자수"]].sum()
           .rename(columns={"연도": "year", "code": "region_code", "사고건수": "elderly_accidents",
                            "사망자수": "elderly_deaths", "부상자수": "elderly_injuries"}))
    allacc = (acc[kinds == "전체"].groupby(["연도", "code"], as_index=False)["사고건수"].sum()
              .rename(columns={"연도": "year", "code": "region_code", "사고건수": "all_accidents"}))
    accidents = (base[["region_code", "year", "elderly_accidents_clean"]]
                 .merge(allacc, on=["region_code", "year"], how="left")
                 .merge(eld, on=["region_code", "year"], how="left"))
    audit["accident_rows"] = len(accidents)
    audit["accident_unmatched"] = int(accidents[["all_accidents", "elderly_accidents"]].isna().any(axis=1).sum())
    audit["elderly_vs_clean_mismatch"] = int((accidents["elderly_accidents"] != accidents["elderly_accidents_clean"]).sum())
    accidents = accidents.drop(columns="elderly_accidents_clean")
    for c in ["all_accidents", "elderly_accidents", "elderly_deaths", "elderly_injuries"]:
        accidents[c] = accidents[c].fillna(0).astype(int)
    audit["gunwi_years"] = int((accidents["region_code"] == str(GUNWI_NEW)).sum())

    # ── 시도 면허·차주 ('전국' 제외 + 17개 합계 검산) ────────────────────────
    lic = _read_csv(paths.F_LICENSE).rename(columns={
        "연도": "year", "시도": "sido_name", "전체_면허소지자수": "total_license", "65세이상_면허소지자수": "license65",
        "75세이상_면허소지자수": "license75", "65세이상_면허비율": "license65_ratio"})
    own = _read_csv(paths.F_OWNER).rename(columns={
        "연도": "year", "시도": "sido_name", "60대_등록대수": "reg_60s", "70대_등록대수": "reg_70s",
        "80대_등록대수": "reg_80s", "90세이상_등록대수": "reg_90plus"})
    national = {"license": lic[lic["sido_name"] == "전국"].copy(), "owner": own[own["sido_name"] == "전국"].copy()}
    checks = {}
    for key, df, cols in [("license", lic, ["total_license", "license65", "license75"]),
                          ("owner", own, ["reg_60s", "reg_70s", "reg_80s", "reg_90plus"])]:
        s17 = df[df["sido_name"] != "전국"].groupby("year")[cols].sum()
        nat = national[key].set_index("year")[cols]
        checks[key] = bool((s17 - nat).abs().to_numpy().max() == 0)
    audit["sido_sum_equals_national"] = checks
    lic = lic[lic["sido_name"] != "전국"].copy()
    own = own[own["sido_name"] != "전국"].copy()
    lic["sido_code"] = lic["sido_name"].map(name_to_code)
    own["sido_code"] = own["sido_name"].map(name_to_code)
    lic["license65_ratio"] = (lic["license65"] * 100 / lic["total_license"]).round(2)
    sido_license = lic[["sido_code", "year", "total_license", "license65", "license75", "license65_ratio"]].reset_index(drop=True)
    sido_owner = own[["sido_code", "year", "reg_60s", "reg_70s", "reg_80s", "reg_90plus"]].reset_index(drop=True)

    # ── FAQ 단계 · 브릿지 · 항목 ────────────────────────────────────────────
    seeds = build_seed_tables()
    faq_items, faq_audit = build_faq_items()
    audit["faq"] = faq_audit

    tables = {
        "sido_master": sido,
        "sigungu_master": sigungu_master,
        "risk_types": seeds["risk_types"],
        "faq_stages": seeds["faq_stages"],
        "risk_stage_map": seeds["risk_stage_map"],
        "district_pop_vehicle": pop_vehicle,
        "district_accidents": accidents[["region_code", "year", "all_accidents", "elderly_accidents", "elderly_deaths", "elderly_injuries"]],
        "sido_elderly_license": sido_license,
        "sido_owner_age_reg": sido_owner,
        "faq_items": faq_items.drop(columns=["source_file"]),
    }
    national_trend = _read_csv(paths.F_NATIONAL).rename(columns={
        "연도": "year", "65세이상_주민등록인구수": "pop65", "전체_자동차_등록대수": "total_vehicles",
        "65세이상_운전자_사고건수": "elderly_accidents", "65세이상_주민_천명당_사고건수": "acc_per_1k_pop65"})
    national["trend"] = national_trend
    return Bundle(tables=tables, audit=audit, national_rows=national)
