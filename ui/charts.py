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
    risk_label = d["risk_type_code"].map(lambda c: RISK_TYPES[c]["label"])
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
REGION_COLORS = ("#155DA3", "#AC420B", "#007562", "#873CA0", "#995000", "#9F325B")


def quadrant(snap: pd.DataFrame, nat_x: float, nat_y: float, highlights: list[str],
             traj: pd.DataFrame | None, height: int = 550, point_label: str = "") -> go.Figure:
    """snap = 선택 지역의 큰 점, traj = 연도별 궤적.
    point_label 을 주면 큰 점의 hover 에 연도 대신 이 글자(예: '6년 평균')를 쓴다."""
    fig = go.Figure()
    xcol, ycol = "acc_per_1k_pop65", "fatality_rate"
    x_span = y_span = 0.5
    for index, code in enumerate(highlights):
        color = REGION_COLORS[index]
        current = snap[snap["region_code"] == code]
        history = traj[traj["region_code"] == code].sort_values("year") if traj is not None else None
        for data, is_history in ((history, True), (current, False)):
            if data is None or data[[xcol, ycol]].dropna().empty:
                continue
            name = data["display_name"].iloc[0]
            x, y = data[xcol] - nat_x, data[ycol] - nat_y
            x_span = max(x_span, x.abs().max() * 1.18)
            y_span = max(y_span, y.abs().max() * 1.18)
            fig.add_trace(go.Scatter(
                x=x, y=y, name=name, legendgroup=code,
                showlegend=is_history or history is None or history[[xcol, ycol]].dropna().empty,
                mode="lines+markers" if is_history else "markers",
                line=dict(color=color, width=2.5, shape="spline", smoothing=0.65),
                marker=dict(color=color, size=7 if is_history else 13, line=dict(color="white", width=1)),
                customdata=data[["year", xcol, ycol, "elderly_accidents", "elderly_deaths"]].values,
                hovertemplate=f"<b>{name}</b> · " + (point_label if (point_label and not is_history) else "%{customdata[0]:.0f}년")
                              + "<br>"
                              "1,000명당 사고 %{customdata[1]:.2f}건 · 치사율 %{customdata[2]:.2f}%"
                              "<br>사고 %{customdata[3]:,.0f}건 · 사망 %{customdata[4]:,.0f}명<extra></extra>"))
    for code, right, top in (("R1_COMPLEX", True, True), ("R2_FATAL", False, True),
                             ("R3_FREQ", True, False), ("R4_STABLE", False, False)):
        risk = RISK_TYPES[code]
        fig.add_shape(type="rect", xref="paper", yref="paper", x0=.5 if right else 0, x1=1 if right else .5,
                      y0=.5 if top else 0, y1=1 if top else .5, layer="below", line_width=0,
                      fillcolor=risk["tint"], opacity=.45)
        fig.add_annotation(xref="paper", yref="paper", x=1 if right else 0, y=1 if top else 0,
                           xanchor="right" if right else "left", yanchor="top" if top else "bottom",
                           text=risk["label"], showarrow=False, font=dict(color=risk["ink"], size=_fs()),
                           bgcolor="rgba(255,255,255,.82)", borderpad=3)
    base_layout(fig, height, margin=dict(l=12, r=12, t=50, b=12))
    for update, span, title in ((fig.update_xaxes, x_span, "전국 평균 대비 1,000명당 사고 차이 (건)"),
                                (fig.update_yaxes, y_span, "전국 평균 대비 치사율 차이 (%p)")):
        update(range=[-span, span], title_text=title, showgrid=True, gridcolor=GRID,
               zeroline=True, zerolinewidth=2, zerolinecolor=REFERENCE)
    fig.update_layout(legend=dict(orientation="h", y=1.01, x=0, yanchor="bottom"), hovermode="closest")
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
    names = [f"<span style='color:{RISK_TYPES[c]['color']}'>●</span> {n}" for n, c in zip(d["display_name"], d["risk_type_code"])]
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
            y=years, x=vals, name=r["label"], orientation="h",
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


_KPI_HOVER = {
    "pop65": "%{y:,.0f}명",
    "elderly_accidents": "%{y:,.0f}건",
    "acc_per_1k_pop65": "%{y:.2f}건",
    "fatality_rate": "%{y:.2f}%",
    "license65": "%{y:,.0f}명",
    "elderly_deaths": "%{y:,.0f}명",
}


def kpi_sparkline(years, values, metric: str, label: str, *, key: str) -> None:
    """연도별 관측점, 양 끝 눈금, 그리고 연도·값 툴팁."""
    xs = [int(year) for year in years]
    ys = [float(v) for v in values]
    if not xs:
        return
    first, last = xs[0], xs[-1]
    ends = [first] if first == last else [first, last]
    color = "#5B6B7F" if metric in {"pop65", "license65"} else "#B42841"
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="lines+markers" if len(xs) > 1 else "markers",
        line=dict(color=color, width=2),
        marker=dict(color=color, size=6, line=dict(color="white", width=1)),
        hovertemplate="%{x:.0f}년 · " + _KPI_HOVER[metric] + "<extra></extra>",
        connectgaps=False,
    ))
    pad = max(0.20, (last - first) * 0.07)
    fig.update_layout(
        height=95, margin=dict(l=4, r=4, t=8, b=26),
        font=dict(family=FONT_STACK, color=INK, size=_fs()),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False, hovermode="closest", hoverdistance=32,
    )
    fig.update_xaxes(
        tickmode="array", tickvals=ends, ticktext=[str(y) for y in ends],
        range=[first - pad, last + pad], fixedrange=True,
        showgrid=False, zeroline=False, showline=False, tickfont=dict(color=INK_2),
    )
    fig.update_yaxes(visible=False, fixedrange=True)
    st.plotly_chart(fig, width="stretch", theme=None, key=key,
                    config={"displayModeBar": False, "scrollZoom": False},
                    alt=f"{label} 연도별 추이, {first}년" + (f"부터 {last}년까지" if last != first else " 관측값"))
