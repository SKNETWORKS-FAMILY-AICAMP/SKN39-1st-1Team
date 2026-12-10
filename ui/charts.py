"""Plotly 차트 — 얇은 마크, 흐린 격자, 텍스트는 잉크 색, 위험유형은 아이콘+라벨과 함께.

색 규칙 (dataviz 검증)
  - 비율 지표 지도: 크림→앰버→크림슨 단일 방향 열지도 (명도 단조)
  - 건수 지표 지도: 네이비 단일 색조
  - 위험유형 4색: CVD ΔE 12.5 · 정상시각 ΔE 22.2 (--pairs all 통과), 앰버·틸은 대비 경고 → 라벨/표 동반
  - 비교 A/B: 파랑 #257DE0 / 주황 #F47230, 전국 평균은 회색 점선(기준선 전용)
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from common.constants import (AGE_RAMP, AXIS, FONT_STACK, GRID, HAIRLINE, HEAT_SCALE, INK, INK_2, METRICS, NAVY,
                        NAVY_SCALE, NEUTRAL_REGION, REFERENCE, RISK_ORDER, RISK_TYPES, SERIES_A, SERIES_B)

RISK_INDEX = {"R4_STABLE": 0, "R3_FREQ": 1, "R2_FATAL": 2, "R1_COMPLEX": 3}
_RISK_STEP = []
for _i, _code in enumerate(["R4_STABLE", "R3_FREQ", "R2_FATAL", "R1_COMPLEX"]):
    _c = RISK_TYPES[_code]["color"]
    _RISK_STEP += [[_i / 4, _c], [(_i + 1) / 4, _c]]


def _fs() -> int:
    return 15 if st.session_state.get("ctx::big_text") else 13


def _subset(geojson: dict, codes) -> dict:
    """트레이스마다 GeoJSON 전체를 넣으면 브라우저로 보내는 JSON이 몇 배로 커진다 → 필요한 지역만."""
    keep = set(codes)
    return {"type": "FeatureCollection", "features": [f for f in geojson["features"] if f["id"] in keep]}


def _scale(colors: list[str]) -> list[list]:
    n = len(colors) - 1
    return [[i / n, c] for i, c in enumerate(colors)]


def base_layout(fig: go.Figure, height: int, margin: dict | None = None, legend: bool = True) -> go.Figure:
    fs = _fs()
    fig.update_layout(
        height=height,
        font=dict(family=FONT_STACK, size=fs, color=INK),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=margin or dict(l=8, r=12, t=10, b=8),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=HAIRLINE, font=dict(family=FONT_STACK, size=fs, color=INK),
                        align="left"),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(size=fs - 1, color=INK_2), itemclick="toggle", itemdoubleclick="toggleothers",
                    title=None),
        separators=".,",
    )
    fig.update_xaxes(showgrid=False, zeroline=False, showline=True, linecolor=AXIS, ticks="outside", tickcolor=AXIS,
                     ticklen=4, tickfont=dict(color=INK_2, size=fs - 1), title=dict(font=dict(color=INK_2, size=fs - 1)),
                     automargin=True)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zeroline=False, showline=False, tickfont=dict(color=INK_2, size=fs - 1),
                     title=dict(font=dict(color=INK_2, size=fs - 1)), automargin=True)
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# 1. 지도 (단계구분도)
# ─────────────────────────────────────────────────────────────────────────────
def choropleth(snap: pd.DataFrame, geojson: dict, mode: str, metric: str, selected: str | None,
               visible_codes: set[str] | None, pin: tuple[float, float] | None, height: int = 640) -> go.Figure:
    """mode: 'rate' | 'count' | 'risk'.  visible_codes 밖의 지역은 회색 바탕으로 그린다."""
    fs = _fs()
    fig = go.Figure()
    d = snap
    if visible_codes is not None:
        rest = d[~d["region_code"].isin(visible_codes)]
        d = d[d["region_code"].isin(visible_codes)]
        if len(rest):
            fig.add_trace(go.Choropleth(
                geojson=_subset(geojson, rest["region_code"]), locations=rest["region_code"], z=np.zeros(len(rest)),
                colorscale=[[0, NEUTRAL_REGION], [1, NEUTRAL_REGION]], showscale=False,
                marker=dict(line=dict(color="#FFFFFF", width=0.5)),
                customdata=rest[["display_name"]].to_numpy(),
                hovertemplate="<b>%{customdata[0]}</b><br>필터 밖 지역 (클릭하면 진단)<extra></extra>",
                selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1)), name="필터 밖"))

    main_geo = geojson if visible_codes is None else _subset(geojson, d["region_code"])
    risk_label = d["risk_type_code"].map(lambda c: f"{RISK_TYPES[c]['icon']} {RISK_TYPES[c]['label']}")
    cd = np.column_stack([
        d["display_name"], d["acc_per_1k_pop65"], d["fatality_rate"], d["elderly_accidents"], d["elderly_deaths"],
        risk_label, d["pop65"], d["elderly_acc_share"]])
    detail = ("1,000명당 사고 %{customdata[1]:.2f}건 · 치사율 %{customdata[2]:.2f}%<br>"
              "고령운전 사고 %{customdata[3]:,}건 · 사망 %{customdata[4]:,}명<br>"
              "65세 이상 %{customdata[6]:,}명 · 고령운전 비중 %{customdata[7]:.1f}%<br>"
              "위험유형 %{customdata[5]}<extra></extra>")
    if mode == "risk":
        z = d["risk_type_code"].map(RISK_INDEX).astype(float)
        fig.add_trace(go.Choropleth(
            geojson=main_geo, locations=d["region_code"], z=z, zmin=0, zmax=3, colorscale=_RISK_STEP, showscale=False,
            marker=dict(line=dict(color="#FFFFFF", width=0.6)), customdata=cd,
            hovertemplate="<b>%{customdata[0]}</b> · %{customdata[5]}<br>" + detail,
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1)), name="위험유형"))
    else:
        m = METRICS[metric]
        vals = d[metric].astype(float)
        lo = float(vals.quantile(0.02)) if mode == "rate" else float(vals.quantile(0.01))
        hi = float(vals.quantile(0.97))
        if hi <= lo:
            hi = lo + 1
        fmt = f",.{m['decimals']}f"
        fig.add_trace(go.Choropleth(
            geojson=main_geo, locations=d["region_code"], z=vals, zmin=lo, zmax=hi,
            colorscale=_scale(HEAT_SCALE if mode == "rate" else NAVY_SCALE),
            marker=dict(line=dict(color="#FFFFFF", width=0.6)), customdata=cd,
            colorbar=dict(title=dict(text=f"{m['short']}<br>({m['unit']})", font=dict(size=fs - 1, color=INK_2)),
                          thickness=10, len=0.55, x=0.99, xanchor="right", y=0.5, outlinewidth=0,
                          tickfont=dict(size=fs - 2, color=INK_2), tickformat=fmt.replace(",", ",") if m["decimals"] else ",d",
                          bgcolor="rgba(255,255,255,0.75)"),
            hovertemplate=f"<b>%{{customdata[0]}}</b><br>{m['label']} <b>%{{z:{fmt}}}{m['unit']}</b><br>" + detail,
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1)), name=m["short"]))

    if selected:
        fig.add_trace(go.Choropleth(
            geojson=_subset(geojson, [selected]), locations=[selected], z=[1], colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            showscale=False, marker=dict(line=dict(color=INK, width=2.6)), hoverinfo="skip", name="선택 지역",
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1))))
        if pin:
            fig.add_trace(go.Scattergeo(
                lon=[pin[0]], lat=[pin[1]], mode="markers", hoverinfo="skip", name="선택 위치",
                marker=dict(size=13, color="#FFFFFF", line=dict(color=INK, width=3), symbol="circle")))

    fig.update_geos(visible=False, projection_type="mercator", fitbounds="locations", bgcolor="rgba(0,0,0,0)",
                    showframe=False, showcoastlines=False, showland=False)
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family=FONT_STACK, size=fs, color=INK), clickmode="event+select",
                      dragmode="pan", uirevision="sd-map", showlegend=False,
                      hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=HAIRLINE,
                                      font=dict(family=FONT_STACK, size=fs, color=INK), align="left"))
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# 2. 4사분면 산점도 (+ 6개년 궤적)
# ─────────────────────────────────────────────────────────────────────────────
def quadrant(snap: pd.DataFrame, nat_x: float, nat_y: float, highlights: list[str], traj: pd.DataFrame | None,
             y_cap: float | None = None, height: int = 640) -> go.Figure:
    fs = _fs()
    fig = go.Figure()
    xs = snap["acc_per_1k_pop65"]
    ys = snap["fatality_rate"]
    pool_x = [xs.max()] + ([traj["acc_per_1k_pop65"].max()] if traj is not None and len(traj) else [])
    pool_y = [ys.max()] + ([traj["fatality_rate"].max()] if traj is not None and len(traj) else [])
    x_max = max(pool_x) * 1.06
    y_max = max(pool_y) * 1.08
    if y_cap is not None:
        y_max = min(y_max, y_cap)
    x_max, y_max = max(x_max, nat_x * 1.6), max(y_max, nat_y * 1.8)

    # 사분면 배경
    quads = {"R1_COMPLEX": (nat_x, x_max, nat_y, y_max), "R2_FATAL": (0, nat_x, nat_y, y_max),
             "R3_FREQ": (nat_x, x_max, 0, nat_y), "R4_STABLE": (0, nat_x, 0, nat_y)}
    for code, (x0, x1, y0, y1) in quads.items():
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=y0, y1=y1, fillcolor=RISK_TYPES[code]["tint"], opacity=0.55,
                      line_width=0, layer="below")
    corner = {"R1_COMPLEX": (x_max, y_max, "right", "top"), "R2_FATAL": (0, y_max, "left", "top"),
              "R3_FREQ": (x_max, 0, "right", "bottom"), "R4_STABLE": (0, 0, "left", "bottom")}
    for code, (x, y, xa, ya) in corner.items():
        r = RISK_TYPES[code]
        sep = "<br>" if ya == "top" else " · "  # 아래쪽 사분면은 높이가 낮아 한 줄로
        fig.add_annotation(x=x, y=y, xanchor=xa, yanchor=ya, showarrow=False, align=xa,
                           text=f"<b>{r['icon']} {r['label']}</b>{sep}<span style='font-size:{fs - 2}px'>{r['axis']}</span>",
                           font=dict(size=fs - (0 if ya == "top" else 1), color=r["ink"]),
                           bgcolor="rgba(255,255,255,0.7)", borderpad=2,
                           xshift=-6 if xa == "right" else 6, yshift=-6 if ya == "top" else 4)

    # 전국 평균 십자선
    fig.add_shape(type="line", x0=nat_x, x1=nat_x, y0=0, y1=y_max, line=dict(color=REFERENCE, width=1.5, dash="dash"))
    fig.add_shape(type="line", x0=0, x1=x_max, y0=nat_y, y1=nat_y, line=dict(color=REFERENCE, width=1.5, dash="dash"))
    fig.add_annotation(x=nat_x, y=y_max * 0.86, xanchor="left", yanchor="middle", showarrow=False,
                       text=f"전국 평균<br>{nat_x:.2f}건", align="left", font=dict(size=fs - 2, color=INK_2), xshift=5)
    fig.add_annotation(x=x_max, y=nat_y, xanchor="right", yanchor="bottom", showarrow=False,
                       text=f"전국 평균 치사율 {nat_y:.2f}%", font=dict(size=fs - 2, color=INK_2), yshift=1)

    # 점: 위험유형별 트레이스 (범례 = 아이콘 + 라벨 + 곳 수)
    for code in RISK_ORDER:
        s = snap[snap["risk_type_code"] == code]
        r = RISK_TYPES[code]
        fig.add_trace(go.Scatter(
            x=s["acc_per_1k_pop65"], y=s["fatality_rate"], mode="markers",
            name=f"{r['icon']} {r['label']} {len(s)}곳",
            marker=dict(size=9, color=r["color"], opacity=0.9, line=dict(color="#FFFFFF", width=1.5)),
            customdata=np.column_stack([s["display_name"], s["elderly_accidents"], s["elderly_deaths"]]),
            hovertemplate=("<b>%{customdata[0]}</b><br>1,000명당 사고 %{x:.2f}건<br>치사율 %{y:.2f}%"
                           "<br>고령운전 사고 %{customdata[1]:,}건 · 사망 %{customdata[2]:,}명<extra>" + r["label"] + "</extra>")))

    # 궤적 (2020 → 2025)
    if traj is not None and len(traj):
        for code, g in traj.groupby("region_code", sort=False):
            g = g.sort_values("year")
            name = g["display_name"].iloc[0]
            fig.add_trace(go.Scatter(
                x=g["acc_per_1k_pop65"], y=g["fatality_rate"], mode="lines+markers", showlegend=False,
                line=dict(color=NAVY, width=2), marker=dict(size=7, color="#FFFFFF", line=dict(color=NAVY, width=2)),
                customdata=np.column_stack([g["year"], g["risk_type_code"].map(lambda c: RISK_TYPES[c]["label"])]),
                hovertemplate=f"<b>{name}</b> %{{customdata[0]}}년<br>1,000명당 %{{x:.2f}}건 · 치사율 %{{y:.2f}}%"
                              "<br>%{customdata[1]}<extra></extra>"))
            if len(g) >= 2:
                a, b = g.iloc[-2], g.iloc[-1]
                fig.add_annotation(x=b["acc_per_1k_pop65"], y=b["fatality_rate"], ax=a["acc_per_1k_pop65"],
                                   ay=a["fatality_rate"], xref="x", yref="y", axref="x", ayref="y", showarrow=True,
                                   arrowhead=3, arrowsize=1.2, arrowwidth=2, arrowcolor=NAVY, text="", standoff=5)
            first, last = g.iloc[0], g.iloc[-1]
            fig.add_annotation(x=first["acc_per_1k_pop65"], y=first["fatality_rate"], text=f"{int(first['year'])}",
                               showarrow=False, font=dict(size=fs - 3, color=INK_2), yshift=-12)
            low = last["fatality_rate"] < y_max * 0.14  # 아래쪽 사분면 라벨과 겹치지 않게 더 위로
            fig.add_annotation(x=last["acc_per_1k_pop65"], y=last["fatality_rate"],
                               text=f"<b>{name}</b> {int(last['year'])}", showarrow=False,
                               font=dict(size=fs - 1, color=INK), bgcolor="rgba(255,255,255,0.88)",
                               borderpad=2, yshift=34 if low else 15)
    # 강조 지역 (궤적 없이 현재 위치만)
    hl = snap[snap["region_code"].isin(highlights)]
    if traj is None and len(hl):
        fig.add_trace(go.Scatter(
            x=hl["acc_per_1k_pop65"], y=hl["fatality_rate"], mode="markers+text", text=hl["display_name"],
            textposition="top center", textfont=dict(size=fs - 1, color=INK), showlegend=False, hoverinfo="skip",
            marker=dict(size=13, color="rgba(0,0,0,0)", line=dict(color=INK, width=2.2))))

    base_layout(fig, height, margin=dict(l=8, r=12, t=36, b=8))
    fig.update_xaxes(title_text="65세 이상 1,000명당 고령운전 사고 (건) →  사고 빈도", range=[0, x_max],
                     showgrid=True, gridcolor=GRID)
    fig.update_yaxes(title_text="치사율 (%) →  사고 심각도", range=[0, y_max])
    fig.update_layout(legend=dict(y=1.01, x=0, yanchor="bottom"), hovermode="closest")
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# 3. 막대 · 선
# ─────────────────────────────────────────────────────────────────────────────
def surge_bars(d: pd.DataFrame, metric: str, start: int, end: int, height: int = 430) -> go.Figure:
    fs = _fs()
    is_1k = metric == "acc_per_1k_pop65"
    dcol = "delta_acc_per_1k" if is_1k else "delta_fatality"
    prev = "prev_acc_per_1k" if is_1k else "prev_fatality"
    now = "acc_per_1k_pop65" if is_1k else "fatality_rate"
    unit = "건" if is_1k else "%p"
    dec = 2
    d = d.iloc[::-1]  # 가장 큰 값이 위로
    names = [f"{RISK_TYPES[c]['icon']} {n}" for n, c in zip(d["display_name"], d["risk_type_code"])]
    labels = [f"+{v:.{dec}f}{unit}  ({p:.2f} → {q:.2f})" for v, p, q in zip(d[dcol], d[prev], d[now])]
    fig = go.Figure(go.Bar(
        x=d[dcol], y=names, orientation="h", marker=dict(color=NAVY, cornerradius=4),
        text=labels, textposition="outside", cliponaxis=False, textfont=dict(color=INK, size=fs - 1),
        customdata=np.column_stack([d["display_name"], d[prev], d[now], d["prev_accidents"], d["elderly_accidents"],
                                    d["risk_type_code"].map(lambda c: RISK_TYPES[c]["label"])]),
        hovertemplate=(f"<b>%{{customdata[0]}}</b><br>{start}년 %{{customdata[1]:.2f}} → {end}년 %{{customdata[2]:.2f}}"
                       f"<br>변화 +%{{x:.2f}}{unit}<br>사고 %{{customdata[3]:,}}건 → %{{customdata[4]:,}}건"
                       "<br>현재 위험유형 %{customdata[5]}<extra></extra>")))
    base_layout(fig, height, margin=dict(l=8, r=16, t=6, b=8), legend=False)
    xmax = float(d[dcol].max()) if len(d) else 1
    fig.update_xaxes(range=[0, xmax * 1.55], showgrid=True, gridcolor=GRID, showline=False, ticks="",
                     title_text=f"{start}→{end}년 증가폭 ({unit})")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=fs, color=INK))
    fig.update_layout(bargap=0.38)
    return fig


def line_compare(series: list[tuple[str, pd.DataFrame, str]], metric: str, national: pd.DataFrame | None,
                 height: int = 380) -> go.Figure:
    """series: [(이름, 연도별 df, 색)]. 이름은 범례 + 선 끝 직접 라벨."""
    fs = _fs()
    m = METRICS[metric]
    fmt = f",.{m['decimals']}f"
    fig = go.Figure()
    if national is not None:
        fig.add_trace(go.Scatter(
            x=national["year"], y=national[metric], name="전국 평균", mode="lines",
            line=dict(color=REFERENCE, width=2, dash="dash"),
            hovertemplate=f"전국 평균 %{{y:{fmt}}}{m['unit']}<extra></extra>"))
    ends = []
    for name, df, color in series:
        fig.add_trace(go.Scatter(
            x=df["year"], y=df[metric], name=name, mode="lines+markers",
            line=dict(color=color, width=2.4), marker=dict(size=8, color=color, line=dict(color="#FFFFFF", width=2)),
            hovertemplate=f"{name} %{{y:{fmt}}}{m['unit']}<extra></extra>"))
        if len(df):
            ends.append((name, float(df[metric].iloc[-1]), int(df["year"].iloc[-1])))
    # 끝점 라벨 (겹치면 위/아래로 비켜 놓기)
    ends.sort(key=lambda t: t[1])
    span = max([e[1] for e in ends] + [1e-9]) - min([e[1] for e in ends] + [0])
    for i, (name, y, x) in enumerate(ends):
        shift = 0
        if i > 0 and abs(y - ends[i - 1][1]) < span * 0.08:
            shift = 12
        fig.add_annotation(x=x, y=y, text=f"<b>{name}</b> {y:{fmt}}{m['unit']}", showarrow=False, xanchor="left",
                           xshift=10, yshift=shift, font=dict(size=fs - 1, color=INK))
    base_layout(fig, height, margin=dict(l=8, r=150, t=30, b=8))
    fig.update_xaxes(dtick=1, tickformat="d", range=[2019.7, 2025.3])
    fig.update_yaxes(title_text=f"{m['short']} ({m['unit']})", rangemode="tozero")
    fig.update_layout(hovermode="x unified")
    return fig


def compare_panels(a: pd.Series, b: pd.Series, name_a: str, name_b: str, metrics: list[str],
                   nat: dict[str, float], height: int = 470) -> go.Figure:
    """지표별 소형 막대 6칸 (단위가 다른 지표를 한 축에 섞지 않는다)."""
    fs = _fs()
    cols = 3
    rows = math.ceil(len(metrics) / cols)
    def _title(m: str) -> str:
        meta = METRICS[m]
        if m in nat and nat[m] is not None:
            ref = "전국" if meta["kind"] == "rate" else "시군구 평균"
            return (f"{meta['label']}<br><span style='font-size:{fs - 2}px;color:{INK_2}'>"
                    f"┄ {ref} {nat[m]:,.{meta['decimals']}f}{meta['unit']}</span>")
        return meta["label"]

    titles = [_title(m) for m in metrics]
    fig = make_subplots(rows=rows, cols=cols, subplot_titles=titles, horizontal_spacing=0.07, vertical_spacing=0.24)
    for i, m in enumerate(metrics):
        r, c = i // cols + 1, i % cols + 1
        meta = METRICS[m]
        va, vb = float(a[m]), float(b[m])
        fmt = f"{{:,.{meta['decimals']}f}}"
        fig.add_trace(go.Bar(
            x=[name_a, name_b], y=[va, vb], marker=dict(color=[SERIES_A, SERIES_B], cornerradius=4),
            cliponaxis=False, showlegend=False, width=0.56,
            hovertemplate="%{x}<br>" + meta["label"] + " %{y:,." + str(meta["decimals"]) + "f}" + meta["unit"] + "<extra></extra>"),
            row=r, col=c)
        # 값 라벨: 막대 텍스트 대신 흰 바탕 주석 — 전국 평균 점선과 겹쳐도 숫자가 가려지지 않는다
        axis = str(i + 1) if i else ""
        for name, v in ((name_a, va), (name_b, vb)):
            fig.add_annotation(x=name, y=v, xref=f"x{axis}", yref=f"y{axis}", text=fmt.format(v) + meta["unit"],
                               showarrow=False, yanchor="bottom", yshift=3, font=dict(color=INK, size=fs - 1),
                               bgcolor="rgba(255,255,255,0.94)", borderpad=1)
        top = max(va, vb)
        if m in nat and nat[m] is not None:
            nv = nat[m]
            top = max(top, nv)
            fig.add_shape(type="line", xref=f"x{i + 1 if i else ''} domain", yref=f"y{i + 1 if i else ''}",
                          x0=0, x1=1, y0=nv, y1=nv, line=dict(color=REFERENCE, width=1.5, dash="dash"), layer="below")
        fig.update_yaxes(range=[0, top * 1.28 if top else 1], row=r, col=c, showticklabels=False, showgrid=False)
    base_layout(fig, height, margin=dict(l=8, r=8, t=52, b=8), legend=False)
    fig.update_yaxes(showticklabels=False, showgrid=False)
    fig.update_xaxes(tickfont=dict(size=fs - 1, color=INK), ticks="", showline=True, linecolor=AXIS)
    for ann in fig.layout.annotations:
        if ann.text in titles:
            ann.font = dict(size=fs, color=INK)
    return fig


def radar(pct_a: list[float], pct_b: list[float], labels: list[str], name_a: str, name_b: str,
          height: int = 430) -> go.Figure:
    fs = _fs()
    theta = labels + labels[:1]
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(r=[50] * len(theta), theta=theta, mode="lines", name="전국 중간(50)",
                                  line=dict(color=REFERENCE, width=1.5, dash="dash"), hoverinfo="skip"))
    for name, vals, color in [(name_a, pct_a, SERIES_A), (name_b, pct_b, SERIES_B)]:
        r = list(vals) + list(vals[:1])
        fig.add_trace(go.Scatterpolar(
            r=r, theta=theta, name=name, mode="lines+markers", fill="toself",
            fillcolor=_rgba(color, 0.10), line=dict(color=color, width=2.4),
            marker=dict(size=8, color=color, line=dict(color="#FFFFFF", width=2)),
            hovertemplate=name + "<br>%{theta}: 상위 %{customdata:.0f}%<extra></extra>",
            customdata=[100 - v for v in r]))
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT_STACK, size=fs, color=INK),
        margin=dict(l=40, r=40, t=40, b=30),
        polar=dict(bgcolor="rgba(0,0,0,0)",
                   radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], ticktext=["25", "50", "75", "100"],
                                   gridcolor=GRID, linecolor=AXIS, tickfont=dict(size=fs - 3, color=INK_2), angle=90),
                   angularaxis=dict(gridcolor=GRID, linecolor=AXIS, tickfont=dict(size=fs - 1, color=INK))),
        legend=dict(orientation="h", y=1.08, x=0.5, xanchor="center", font=dict(size=fs - 1, color=INK_2)),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=HAIRLINE, font=dict(family=FONT_STACK, size=fs, color=INK)))
    return fig


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def license_bars(lic: pd.DataFrame, highlight: dict[str, str], nat_ratio: float, height: int = 360) -> go.Figure:
    """17개 시도 65세 이상 면허 비율. highlight: {시도명: 색}."""
    fs = _fs()
    d = lic.sort_values("license65_ratio", ascending=False)
    colors = [highlight.get(s, "#C9D1DC") for s in d["sido_short"]]
    text = [f"{v:.1f}%" if s in highlight else "" for s, v in zip(d["sido_short"], d["license65_ratio"])]
    fig = go.Figure(go.Bar(
        x=d["sido_short"], y=d["license65_ratio"], marker=dict(color=colors, cornerradius=3), text=text,
        textposition="outside", cliponaxis=False, textfont=dict(color=INK, size=fs + 1),
        customdata=np.column_stack([d["license65"], d["license75"]]),
        hovertemplate="<b>%{x}</b><br>65세 이상 면허 비율 %{y:.2f}%<br>65세 이상 %{customdata[0]:,}명 · 75세 이상 %{customdata[1]:,}명<extra></extra>"))
    fig.add_hline(y=nat_ratio, line=dict(color=REFERENCE, width=1.5, dash="dash"))
    fig.add_annotation(xref="paper", x=1, y=nat_ratio, xanchor="right", yanchor="bottom", showarrow=False,
                       text=f"전국 {nat_ratio:.1f}%", font=dict(size=fs - 2, color=INK_2))
    base_layout(fig, height, margin=dict(l=8, r=8, t=14, b=8), legend=False)
    fig.update_yaxes(title_text="전체 면허 중 65세 이상 (%)", rangemode="tozero")
    fig.update_xaxes(tickfont=dict(size=fs - 1, color=INK), ticks="")
    fig.update_layout(bargap=0.3)
    return fig


def owner_age_stack(rows: list[tuple[str, pd.Series]], height: int = 250) -> go.Figure:
    """시도별 60대·70대·80대·90세+ 차량 소유 구성비 (100% 누적 가로막대, 2px 간격)."""
    fs = _fs()
    cols = [("reg_60s", "60대"), ("reg_70s", "70대"), ("reg_80s", "80대"), ("reg_90plus", "90세 이상")]
    names = [r[0] for r in rows][::-1]
    totals = {n: sum(float(s[c]) for c, _ in cols) for n, s in rows}
    text_colors = [INK, INK, "#FFFFFF", "#FFFFFF"]
    fig = go.Figure()
    for (c, label), color, tc in zip(cols, AGE_RAMP, text_colors):
        vals = [float(dict(rows)[n][c]) for n in names]
        pct = [v / totals[n] * 100 if totals[n] else 0 for v, n in zip(vals, names)]
        fig.add_trace(go.Bar(
            y=names, x=pct, name=label, orientation="h", marker=dict(color=color, line=dict(color="#FFFFFF", width=2)),
            text=[f"{p:.1f}%" if p >= 5 else "" for p in pct], textposition="inside", insidetextanchor="middle",
            textfont=dict(color=tc, size=fs - 2), customdata=vals,
            hovertemplate=f"%{{y}} · {label}<br>%{{x:.1f}}% (%{{customdata:,.0f}}대)<extra></extra>"))
    base_layout(fig, height, margin=dict(l=8, r=8, t=34, b=8))
    fig.update_layout(barmode="stack", bargap=0.35, legend=dict(traceorder="normal"))
    fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=False, showline=False, ticks="")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=fs, color=INK))
    return fig


def indexed_trend(nat: pd.DataFrame, height: int = 360) -> go.Figure:
    """2020=100 지수: 65세 이상 인구(회색 기준) · 65세 이상 면허소지자 · 고령운전 사고."""
    fs = _fs()
    base = nat.iloc[0]
    series = [("65세 이상 인구", "pop65", "#7C8899", 2.0),
              ("65세 이상 면허소지자", "license65", SERIES_A, 2.6),
              ("고령운전 사고", "elderly_accidents", SERIES_B, 2.6)]
    fig = go.Figure()
    ends = []
    for label, col, color, w in series:
        idx = nat[col] / base[col] * 100
        fig.add_trace(go.Scatter(
            x=nat["year"], y=idx, name=label, mode="lines+markers", line=dict(color=color, width=w),
            marker=dict(size=7 if w < 2.5 else 8, color=color, line=dict(color="#FFFFFF", width=2)),
            customdata=nat[col], hovertemplate=f"{label} %{{y:.1f}} (%{{customdata:,.0f}})<extra></extra>"))
        ends.append((label, float(idx.iloc[-1])))
    ends.sort(key=lambda t: t[1])
    prev_y = None
    for label, y in ends:
        shift = 0
        if prev_y is not None and abs(y - prev_y) < 3.5:
            shift = 11
        fig.add_annotation(x=int(nat["year"].iloc[-1]), y=y, text=f"<b>{label}</b> {y - 100:+.0f}%", showarrow=False,
                           xanchor="left", xshift=10, yshift=shift, font=dict(size=fs - 1, color=INK))
        prev_y = y
    fig.add_hline(y=100, line=dict(color=AXIS, width=1))
    base_layout(fig, height, margin=dict(l=8, r=190, t=12, b=8), legend=False)  # 선 끝에 이름 → 범례 생략
    fig.update_xaxes(dtick=1, tickformat="d", range=[2019.8, 2025.2])
    fig.update_yaxes(title_text="2020년 = 100")
    fig.update_layout(hovermode="x unified")
    return fig


def risk_share_bars(matrix: pd.DataFrame, height: int = 300) -> go.Figure:
    """연도별 위험유형 구성 (100% 누적 가로막대)."""
    fs = _fs()
    years = [str(y) for y in matrix.index][::-1]
    text_color = {"R1_COMPLEX": "#FFFFFF", "R2_FATAL": INK, "R3_FREQ": "#FFFFFF", "R4_STABLE": INK}
    fig = go.Figure()
    for code in RISK_ORDER:
        r = RISK_TYPES[code]
        vals = matrix[code].to_numpy()[::-1]
        fig.add_trace(go.Bar(
            y=years, x=vals, name=f"{r['icon']} {r['label']}", orientation="h",
            marker=dict(color=r["color"], line=dict(color="#FFFFFF", width=2)),
            text=[f"{v}" for v in vals], textposition="inside", insidetextanchor="middle",
            textfont=dict(color=text_color[code], size=fs - 1),
            hovertemplate="%{y}년 · " + r["label"] + " %{x}곳<extra></extra>"))
    base_layout(fig, height, margin=dict(l=8, r=8, t=34, b=8))
    fig.update_layout(barmode="stack", bargap=0.3, legend=dict(traceorder="normal"))
    fig.update_xaxes(range=[0, 229], showgrid=False, showline=False, ticks="", title_text="시군구 수 (총 229곳)")
    fig.update_yaxes(showgrid=False, tickfont=dict(size=fs, color=INK))
    return fig


def simple_hbars(labels: list[str], values: list[float], height: int = 240, color: str = NAVY,
                 suffix: str = "건", highlight: str | None = None) -> go.Figure:
    fs = _fs()
    labels, values = labels[::-1], values[::-1]
    colors = [color if (highlight is None or l == highlight) else "#B8C3D1" for l in labels]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", marker=dict(color=colors, cornerradius=3),
        text=[f"{v:,.0f}{suffix}" for v in values], textposition="outside", cliponaxis=False,
        textfont=dict(color=INK, size=fs - 1), hovertemplate="%{y}: %{x:,}" + suffix + "<extra></extra>"))
    base_layout(fig, height, margin=dict(l=8, r=30, t=4, b=4), legend=False)
    fig.update_xaxes(visible=False, range=[0, max(values) * 1.25 if values else 1])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=fs - 1, color=INK))
    fig.update_layout(bargap=0.35)
    return fig


def region_trend(df: pd.DataFrame, national: pd.DataFrame, metric: str, name: str, height: int = 240) -> go.Figure:
    """진단 리포트의 6개년 미니 추이 (지역 vs 전국 평균)."""
    return line_compare([(name, df, NAVY)], metric, national, height=height)
