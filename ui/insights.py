"""숫자를 사람이 읽는 문장으로 — 진단 코멘트, 비교 요약, 추이 인사이트."""
from __future__ import annotations

import math

import pandas as pd

from common.constants import METRICS, RISK_TYPES, STAGES, RISK_STAGE_MAP
from ui.components import esc, josa, mi


def _ratio_phrase(v: float, nat: float, unit: str, dec: int) -> tuple[int, str]:
    """(-1/0/1, '전국 평균(4.23건)보다 20% 낮은' 식의 구절)"""
    base = f"전국 평균({nat:,.{dec}f}{unit})"
    if not nat or v is None or (isinstance(v, float) and math.isnan(v)):
        return 0, base
    r = v / nat
    if r >= 1.995:
        return 1, f"{base}의 <b>{r:.1f}배</b>"
    if r >= 1.03:
        return 1, f"{base}보다 <b>{(r - 1) * 100:.0f}% 높은</b> 수준"
    if r > 0.97:
        return 0, f"{base}과 <b>비슷한</b> 수준"
    return -1, f"{base}보다 <b>{(1 - r) * 100:.0f}% 낮은</b> 수준"


def diagnosis_comment(row: pd.Series, prev_row: pd.Series | None = None) -> str:
    name = esc(row["sigungu_name"])
    _, f_txt = _ratio_phrase(row["acc_per_1k_pop65"], row["nat_acc_per_1k_pop65"], "건", 2)
    rate = row["fatality_rate"]
    nat_rate = row["nat_fatality_rate"]
    gap = rate - nat_rate
    gap_text = f"{gap:+.2f}%p" if abs(gap) >= 0.005 else "0.00%p"
    s = (f"<b>{josa(name, '은/는')}</b> 65세 이상 주민 1,000명당 사고가 "
         f"<b>{row['acc_per_1k_pop65']:.2f}건</b>으로 {f_txt}입니다. "
         f"치사율은 <b>{rate:.2f}%</b>(전국 {nat_rate:.2f}%, {gap_text})입니다.")
    if prev_row is not None and prev_row["risk_type_code"] != row["risk_type_code"]:
        risk = RISK_TYPES[row["risk_type_code"]]
        p = RISK_TYPES[prev_row["risk_type_code"]]
        s += (f"<br><span style='font-size:0.9em;color:#5B6B7F'>{mi('push_pin')} {int(prev_row['year'])}년 "
              f"{mi(p['mi'])} {p['label']} → {int(row['year'])}년 {mi(risk['mi'])} {josa(risk['label'], '으로/로')} 바뀌었습니다.</span>")
    return s


def small_sample_note(row: pd.Series, min_n: int = 20) -> str | None:
    n = int(row["elderly_accidents"])
    if n < min_n:
        return (f"고령운전 사고가 {n}건뿐이라 사망 1명만으로도 치사율이 {100 / max(n, 1):.1f}%p씩 움직입니다. "
                f"치사율은 참고용으로 보고, 여러 해의 추이를 함께 확인하세요.")
    return None


def compare_summary(a: pd.Series, b: pd.Series, name_a: str, name_b: str) -> list[str]:
    out: list[str] = []
    ra, rb = RISK_TYPES[a["risk_type_code"]], RISK_TYPES[b["risk_type_code"]]
    pairs = []
    for m in ["acc_per_1k_pop65", "fatality_rate", "elderly_acc_share", "pop65", "total_vehicles", "elderly_accidents"]:
        va, vb = float(a[m]), float(b[m])
        if va <= 0 or vb <= 0:
            continue
        pairs.append((abs(math.log(vb / va)), m, va, vb))
    pairs.sort(reverse=True)
    for _, m, va, vb in pairs[:3]:
        meta = METRICS[m]
        hi, lo, vh, vl = (name_b, name_a, vb, va) if vb > va else (name_a, name_b, va, vb)
        r = vh / vl
        ratio = f"{r:.1f}배" if r >= 1.95 else f"{(r - 1) * 100:.0f}% 더 높음"
        out.append(f"<b>{esc(meta['label'])}</b>: {esc(hi)} {vh:,.{meta['decimals']}f}{meta['unit']} vs "
                   f"{esc(lo)} {vl:,.{meta['decimals']}f}{meta['unit']} → <b>{esc(hi)} 쪽이 {ratio}</b>")
    if a["risk_type_code"] == b["risk_type_code"]:
        out.append(f"두 지역 모두 <b>{mi(ra['mi'])} {esc(ra['label'])}</b> 유형 ({esc(ra['axis'])}) — 같은 대응 단계를 공유합니다.")
    else:
        sa = [STAGES[s]["short"] for r_, s, p in sorted(RISK_STAGE_MAP, key=lambda t: t[2]) if r_ == a["risk_type_code"]]
        sb = [STAGES[s]["short"] for r_, s, p in sorted(RISK_STAGE_MAP, key=lambda t: t[2]) if r_ == b["risk_type_code"]]
        out.append(f"위험 구조가 다릅니다: {esc(name_a)}는 <b style='color:{ra['ink']}'>{mi(ra['mi'])} {esc(ra['label'])}</b>"
                   f"({esc(ra['axis'])}), {esc(name_b)}는 <b style='color:{rb['ink']}'>{mi(rb['mi'])} {esc(rb['label'])}</b>"
                   f"({esc(rb['axis'])}). 우선 안내할 정보도 <b>{esc(' · '.join(sa))}</b> ↔ <b>{esc(' · '.join(sb))}</b>로 달라집니다.")
    return out


def national_insights(nat: pd.DataFrame) -> list[str]:
    a, b = nat.iloc[0], nat.iloc[-1]
    y0, y1 = int(a["year"]), int(b["year"])
    acc = (b["elderly_accidents"] / a["elderly_accidents"] - 1) * 100
    pop = (b["pop65"] / a["pop65"] - 1) * 100
    lic = (b["license65"] / a["license65"] - 1) * 100
    death = (b["elderly_deaths"] / a["elderly_deaths"] - 1) * 100
    return [
        f"{y0}→{y1}년 고령운전 사고는 <b>{acc:+.1f}%</b> 늘어, 같은 기간 65세 이상 인구 증가율(<b>{pop:+.1f}%</b>)보다 빠르게 증가했습니다.",
        f"65세 이상 운전면허 소지자는 <b>{lic:+.1f}%</b> — 운전하는 고령층 자체가 늘면서 사고 노출이 커지고 있습니다.",
        f"사망자는 {int(a['elderly_deaths']):,}명 → <b>{int(b['elderly_deaths']):,}명</b>({death:+.1f}%), "
        f"치사율은 {a['fatality_rate']:.2f}% → {b['fatality_rate']:.2f}%로 낮아졌지만 사고 건수 증가가 이를 상쇄합니다.",
    ]


def trend_insights(changes: pd.DataFrame, transitions: pd.DataFrame, streak: pd.Series, start: int, end: int,
                   view: pd.DataFrame) -> list[str]:
    out = []
    n_worse = len(transitions)
    to_r1 = int((transitions["risk_type_code"] == "R1_COMPLEX").sum())
    out.append(f"{start}→{end}년 위험유형이 더 나빠진 곳은 <b>{n_worse}곳</b>, 그중 <b>{to_r1}곳</b>이 "
               f"<b style='color:{RISK_TYPES['R1_COMPLEX']['ink']}'>{mi(RISK_TYPES['R1_COMPLEX']['mi'])} 복합 고위험</b>으로 들어왔습니다.")
    up = changes[changes["delta_acc_per_1k"] > 0]
    out.append(f"229곳 중 <b>{len(up)}곳</b>에서 65세 이상 1,000명당 사고가 늘었습니다 "
               f"(중앙값 {changes['delta_acc_per_1k'].median():+.2f}건).")
    long = streak[streak >= 3]
    if len(long):
        names = view[(view["year"] == end) & view["region_code"].isin(long.index)].set_index("region_code")["display_name"]
        top = long.sort_values(ascending=False).head(4)
        txt = ", ".join(f"{esc(names.get(c, c))}({int(v)}년)" for c, v in top.items())
        out.append(f"1,000명당 사고가 <b>3년 이상 연속 증가</b>한 곳 {len(long)}곳 — 예: {txt}")
    g = view[(view["display_name"] == "전남 곡성군")].sort_values("year")
    if len(g):
        seq = " → ".join(f"{int(r.year) % 100:02d}년 {mi(RISK_TYPES[r.risk_type_code]['mi'])}" for r in g.itertuples())
        out.append(f"<b>전남 곡성군</b>은 2020~2024년 내내 {mi(RISK_TYPES['R2_FATAL']['mi'])} 치명사고 주의였다가 2025년 1,000명당 사고가 전국 평균을 넘어 "
                   f"<b>{mi(RISK_TYPES['R1_COMPLEX']['mi'])} 복합 고위험</b>으로 바뀌었습니다 ({seq}).")
    return out
