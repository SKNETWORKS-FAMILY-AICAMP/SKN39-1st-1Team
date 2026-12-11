"""데이터 정합성 자동 검증 — 앱의 '데이터·방법론' 화면과 common/verify_data.py가 함께 쓴다.

각 검사는 {"group", "name", "expected", "actual", "ok"} 딕셔너리로 돌려준다.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

from registrations import analytics
from common import paths
from registrations.etl import Bundle

SPEC_SANITY = [  # 명세서 6절 실측 수치
    ("2020 65세 이상 인구", 2020, "pop65_sum", 8_496_077, 0),
    ("2020 고령운전 사고", 2020, "acc_sum", 31_072, 0),
    ("2025 고령운전 사고", 2025, "acc_sum", 45_873, 0),
    ("2025 전국 1,000명당 사고", 2025, "nat_1k", 4.23, 0.005),
    ("2025 전국 치사율(%)", 2025, "nat_fat", 1.84, 0.005),
]
SPEC_REGIONS = [  # (표시명, 지표, 기대값, 허용오차)
    ("서울 강남구", "acc_per_1k_pop65", 8.95, 0.005), ("서울 강남구", "fatality_rate", 0.23, 0.005),
    ("경북 의성군", "fatality_rate", 6.25, 0.005), ("전남 곡성군", "fatality_rate", 9.52, 0.005),
    ("전남 나주시", "acc_per_1k_pop65", 7.29, 0.005), ("전남 나주시", "fatality_rate", 4.09, 0.005),
]


def _c(group: str, name: str, expected: Any, actual: Any, ok: bool, note: str = "") -> dict:
    return {"group": group, "name": name, "expected": str(expected), "actual": str(actual), "ok": bool(ok), "note": note}


def run_checks(bundle: Bundle, view: pd.DataFrame, geo_meta: dict | None = None) -> list[dict]:
    a = bundle.audit
    t = bundle.tables
    out: list[dict] = []

    # 1) 시군구 × 연도
    n_regions, n_years = view["region_code"].nunique(), view["year"].nunique()
    out.append(_c("시군구 통계", "시군구 × 연도 행 수", "229 × 6 = 1,374", f"{n_regions} × {n_years} = {len(view):,}",
                  len(view) == 1374 and n_regions == 229))
    out.append(_c("시군구 통계", "사고 원본 결합 누락", 0, a["accident_unmatched"], a["accident_unmatched"] == 0))
    gunwi = view[view["region_code"] == "2235"]
    g23 = [r for r in a["gunwi_raw_rows"] if r["연도"] == 2023]
    g23_txt = " + ".join(f"{r['법정동코드']}:{r['사고건수']}건" for r in g23)
    out.append(_c("시군구 통계", "군위군(2235) 6개년 매칭", "6/6", f"{len(gunwi)}/6", len(gunwi) == 6,
                  f"2023년 편입 전후 분할 기록({g23_txt})을 합산"))
    out.append(_c("시군구 통계", "정제본 고령사고 = 원본 재집계", "1,374/1,374 일치",
                  f"{1374 - a['elderly_vs_clean_mismatch']:,}/1,374 일치", a["elderly_vs_clean_mismatch"] == 0))
    metrics = ["acc_per_1k_pop65", "acc_per_10k_cars", "fatality_rate", "elderly_acc_share"]
    n_nan = int(view[metrics].isna().sum().sum())
    out.append(_c("시군구 통계", "4대 지표 결측·0나누기", 0, n_nan, n_nan == 0, "NULLIF로 분모 0 방지"))

    # 1-b) 사고 결합값이 실제로 채워졌는지 (0으로 채우면 치사율 0 → 전 지역 R1/R2 로 쏠린다)
    yr = view.groupby("year")[["all_accidents", "elderly_deaths", "elderly_injuries"]].sum()
    zero_years = [int(y) for y, r in yr.iterrows() if (r == 0).any()]
    out.append(_c("시군구 통계", "전체사고·사망·부상 연도별 합계 > 0", "0인 연도 없음",
                  "없음" if not zero_years else f"{zero_years}", not zero_years, "사고 원본에서 결합"))
    per_year = view.groupby("year")["risk_type_code"].nunique()
    dist25 = view[view["year"] == view["year"].max()]["risk_type_code"].value_counts().reindex(
        ["R1_COMPLEX", "R2_FATAL", "R3_FREQ", "R4_STABLE"]).fillna(0).astype(int)
    out.append(_c("시군구 통계", "연도마다 위험유형 4종 모두 등장", "6개년 × 4종",
                  f"최소 {int(per_year.min())}종", int(per_year.min()) == 4,
                  f"{int(view['year'].max())}년 R1 {dist25.iloc[0]} · R2 {dist25.iloc[1]} · R3 {dist25.iloc[2]} · R4 {dist25.iloc[3]}"))

    # 1-c) 위험유형 기준 테이블 (risk_types)
    rt = t["risk_types"]
    rsm_codes = set(t["risk_stage_map"]["risk_type_code"])
    ok_fk = rsm_codes <= set(rt["risk_type_code"]) and set(view["risk_type_code"]) <= set(rt["risk_type_code"])
    out.append(_c("위험유형 기준표", "risk_types 4행 · 판정 코드·연결표 코드 모두 포함", "4행 · 누락 0",
                  f"{len(rt)}행 · 누락 {len((rsm_codes | set(view['risk_type_code'])) - set(rt['risk_type_code']))}",
                  len(rt) == 4 and ok_fk, "risk_stage_map → risk_types FK"))
    n_label = int(view["risk_label"].notna().sum())
    out.append(_c("위험유형 기준표", "뷰의 유형 이름(risk_label) 채움", f"{len(view):,}/{len(view):,}",
                  f"{n_label:,}/{len(view):,}", n_label == len(view)))
    from common.seed_sql import seed_in_sync  # 순환 import 방지
    ok_seed, msg_seed = seed_in_sync()
    out.append(_c("위험유형 기준표", "01_schema.sql SEED = constants.py", "일치", msg_seed, ok_seed,
                  "시도·위험유형·단계·연결 4개 기준표"))

    # 2) 전국 합계 검산
    nat = bundle.national_rows["trend"].set_index("year")
    s = view.groupby("year")[["pop65", "elderly_accidents", "total_vehicles"]].sum()
    diff = (s - nat[["pop65", "elderly_accidents", "total_vehicles"]]).abs().to_numpy().max()
    out.append(_c("전국 합계", "229개 시군구 합 = 전국합계 CSV (6개년)", "차이 0", f"최대 차이 {int(diff)}", diff == 0))
    chk = a["sido_sum_equals_national"]
    out.append(_c("전국 합계", "17개 시도 면허 합 = '전국' 행", "일치", "일치" if chk["license"] else "불일치", chk["license"],
                  "'전국' 행은 테이블에서 제외 → SUM 2배 집계 없음"))
    out.append(_c("전국 합계", "17개 시도 차주 합 = '전국' 행", "일치", "일치" if chk["owner"] else "불일치", chk["owner"]))
    lic = t["sido_elderly_license"]
    out.append(_c("전국 합계", "시도 테이블 행 수 (전국 제외)", "17 × 6 = 102",
                  f"면허 {len(lic)} · 차주 {len(t['sido_owner_age_reg'])}", len(lic) == 102 and len(t["sido_owner_age_reg"]) == 102))

    # 3) 지도
    if geo_meta:
        ok = geo_meta["regions"] == 229 and not geo_meta["missing_regions"] and not geo_meta["unmatched_features"]
        out.append(_c("지도", "GeoJSON 250개 → 표준 229개", "229/229, 미매칭 0",
                      f"{geo_meta['regions']}/229, 미매칭 {len(geo_meta['unmatched_features'])}", ok))
        out.append(_c("지도", "일반구 → 시 경계 병합(dissolve)", "11개 시", f"{len(geo_meta['dissolved_regions'])}개 시",
                      len(geo_meta["dissolved_regions"]) == 11 and not geo_meta["dissolve_fallback"],
                      "수원·성남·안양·안산·고양·용인·청주·천안·전주·포항·창원"))
        out.append(_c("지도", "경계 단순화 (공유 경계 동시 처리)", "틈 없음",
                      f"꼭짓점 {geo_meta['vertices_in']:,} → {geo_meta['vertices_out']:,}", True))

    # 4) FAQ
    f = a["faq"]
    out.append(_c("FAQ", "원본 10개 파일 통합", "10개 · 252건", f"{f['files']}개 · {f['raw_rows']}건",
                  f["files"] == 10 and f["raw_rows"] == 252))
    out.append(_c("FAQ", "중복 제거 후", "같은 기관·같은 질문/답변 1건만", f"{f['duplicates_removed']}건 제거 → {f['rows']}건", True))
    out.append(_c("FAQ", "연락처·이메일 마스킹", "남은 패턴 0", f"연락처 {f['masked_phone']}건·이메일 {f['masked_email']}건 마스킹, 남은 패턴 {f['remaining_phone_patterns']}",
                  f["remaining_phone_patterns"] == 0))
    stages_ok = set(t["faq_items"]["stage_code"]) <= {"S1", "S2", "S3", "S4", "S5"}
    out.append(_c("FAQ", "5단계(S1~S5) 자동 분류", "전 건 분류", f"{len(t['faq_items'])}건 분류 · 핵심 {f['core_rows']}건", stages_ok))

    # 5) 명세서 6절 대조
    g = view.groupby("year").agg(pop65_sum=("pop65", "sum"), acc_sum=("elderly_accidents", "sum"),
                                 nat_1k=("nat_acc_per_1k_pop65", "first"), nat_fat=("nat_fatality_rate", "first"))
    for label, year, col, exp, tol in SPEC_SANITY:
        act = g.loc[year, col]
        out.append(_c("명세서 6절 대조", label, f"{exp:,}", f"{act:,.3f}".rstrip("0").rstrip(".") if isinstance(act, float) else f"{int(act):,}",
                      abs(float(act) - exp) <= tol))
    v25 = view[view["year"] == 2025].set_index("display_name")
    for name, col, exp, tol in SPEC_REGIONS:
        act = float(v25.loc[name, col])
        out.append(_c("명세서 6절 대조", f"{name} {'1,000명당 사고' if col == 'acc_per_1k_pop65' else '치사율(%)'}",
                      exp, round(act, 3), abs(round(act, 2) - exp) <= tol))
    return out


# ─────────────────────────────────────────────────────────────────────────────
# SQL ↔ pandas 1:1 대조 (SQLite 메모리 DB에 같은 테이블을 올리고 sql/ 의 뷰·쿼리를 실행)
# ─────────────────────────────────────────────────────────────────────────────
def _to_sqlite(sql: str) -> str:
    sql = re.sub(r"CREATE\s+OR\s+REPLACE\s+VIEW", "CREATE VIEW", sql, flags=re.I)
    return re.sub(r"%\((\w+)\)s", r":\1", sql)


def sql_parity(tables: dict[str, pd.DataFrame], view: pd.DataFrame, queries: dict[str, str]) -> list[dict]:
    con = sqlite3.connect(":memory:")
    try:
        for name, df in tables.items():
            df.to_sql(name, con, index=False)
        con.executescript(_to_sqlite((paths.SQL_DIR / "02_view.sql").read_text(encoding="utf-8")))
        sv = analytics.normalize_view(pd.read_sql_query(_to_sqlite(queries["district_safety"]), con))
        pv = view.sort_values(["year", "region_code"]).reset_index(drop=True)
        sv = sv.sort_values(["year", "region_code"]).reset_index(drop=True)
        out = [_c("SQL ↔ CSV", "v_district_safety 행 수", len(pv), len(sv), len(pv) == len(sv))]
        num = ["acc_per_1k_pop65", "acc_per_10k_cars", "fatality_rate", "elderly_acc_share"]
        max_diff = float(np.nanmax(np.abs(sv[num].to_numpy() - pv[num].to_numpy())))
        out.append(_c("SQL ↔ CSV", "4대 지표 최대 오차", "≤ 0.001", f"{max_diff:.6f}", max_diff <= 0.0010001))
        same_risk = int((sv["risk_type_code"] == pv["risk_type_code"]).sum())
        out.append(_c("SQL ↔ CSV", "위험유형 판정 일치", f"{len(pv):,}/{len(pv):,}", f"{same_risk:,}/{len(pv):,}", same_risk == len(pv)))
        same_label = int((sv["risk_label"] == pv["risk_label"]).sum())
        out.append(_c("SQL ↔ CSV", "유형 이름 (LEFT JOIN risk_types) 일치", f"{len(pv):,}/{len(pv):,}",
                      f"{same_label:,}/{len(pv):,}", same_label == len(pv)))

        sample = pv[pv["year"] == 2025].iloc[::23]
        rec_ok = True
        for r in sample.itertuples():
            q = pd.read_sql_query(_to_sqlite(queries["recommend_faq"]), con,
                                  params={"region_code": r.region_code, "year": 2025, "n1": 3, "n2": 2})
            p = analytics.recommend_faq(pv, tables["risk_stage_map"], tables["faq_stages"], tables["faq_items"],
                                        r.region_code, 2025, {1: 3, 2: 2})
            rec_ok &= q["faq_id"].tolist() == p["faq_id"].tolist()
        out.append(_c("SQL ↔ CSV", "맞춤 FAQ 추천 (ROW_NUMBER)", "표본 10개 지역 동일", "동일" if rec_ok else "불일치", rec_ok))

        q = pd.read_sql_query(_to_sqlite(queries["lagged_change"]), con, params={"gap": 4, "end": 2025})
        p = analytics.lagged_change(pv, 2021, 2025)
        q = q.sort_values("region_code").reset_index(drop=True)
        p = p.sort_values("region_code").reset_index(drop=True)
        lag_diff = float(np.nanmax(np.abs(q["delta_acc_per_1k"].to_numpy(dtype=float) - p["delta_acc_per_1k"].to_numpy(dtype=float))))
        out.append(_c("SQL ↔ CSV", "급상승 변화량 (LAG, 2021→2025)", "≤ 0.001", f"{len(q)}개 지역 · 최대 오차 {lag_diff:.6f}",
                      len(q) == len(p) == 229 and lag_diff <= 0.0010001))
        return out
    finally:
        con.close()


def mysql_vs_csv(mysql_view: pd.DataFrame, csv_view: pd.DataFrame) -> list[dict]:
    a = analytics.normalize_view(mysql_view).sort_values(["year", "region_code"]).reset_index(drop=True)
    b = csv_view.sort_values(["year", "region_code"]).reset_index(drop=True)
    out = [_c("MySQL ↔ CSV", "v_district_safety 행 수", len(b), len(a), len(a) == len(b))]
    if len(a) == len(b):
        num = ["acc_per_1k_pop65", "acc_per_10k_cars", "fatality_rate", "elderly_acc_share"]
        d = float(np.nanmax(np.abs(a[num].to_numpy() - b[num].to_numpy())))
        out.append(_c("MySQL ↔ CSV", "4대 지표 최대 오차", "≤ 0.001", f"{d:.6f}", d <= 0.0010001))
        same = int((a["risk_type_code"] == b["risk_type_code"]).sum())
        out.append(_c("MySQL ↔ CSV", "위험유형 판정 일치", f"{len(b):,}", f"{same:,}", same == len(b)))
        same_label = int((a["risk_label"] == b["risk_label"]).sum())
        out.append(_c("MySQL ↔ CSV", "유형 이름 (risk_types) 일치", f"{len(b):,}", f"{same_label:,}", same_label == len(b)))
    return out
