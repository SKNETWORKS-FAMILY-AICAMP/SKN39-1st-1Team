"""화면 공통 요소: 전역 CSS, 헤더, 배지, 카드, 미터, FAQ 카드, 포맷터, 상태 동기화."""
from __future__ import annotations

import html
import math
import re
from typing import Any, Callable, Iterable

import streamlit as st

from common.constants import (INK, INK_2, METRICS, NAVY, RISK_TYPES, STAGES, TEAL_INK)

# ─────────────────────────────────────────────────────────────────────────────
# 상태: 페이지를 오가도 유지되는 값(ctx::)과 위젯 키(w::)를 분리
#   위젯은 페이지를 벗어나면 상태가 지워지므로, 값은 ctx::에 두고
#   위젯을 그리기 직전에 w::로 복사한다(index/value 인자는 넘기지 않는다).
# ─────────────────────────────────────────────────────────────────────────────
def ctx(key: str, default: Any = None) -> Any:
    return st.session_state.get(f"ctx::{key}", default)


def set_ctx(**values: Any) -> None:
    for k, v in values.items():
        st.session_state[f"ctx::{k}"] = v


def bind(key: str, default: Any, valid: Iterable[Any] | None = None) -> tuple[str, Callable[[], None]]:
    """위젯 키와 on_change 콜백을 돌려준다. valid가 주어지면 범위를 벗어난 값은 default로 되돌린다."""
    ck, wk = f"ctx::{key}", f"w::{key}"
    cur = st.session_state.get(ck, default)
    if valid is not None:
        options = list(valid)
        if isinstance(cur, list):
            cur = [c for c in cur if c in options]
        elif cur not in options:
            cur = default
    st.session_state[ck] = cur
    st.session_state[wk] = cur

    def _sync() -> None:
        st.session_state[ck] = st.session_state[wk]

    return wk, _sync


def goto(page: str, **values: Any) -> None:
    """콜백 안에서 호출: 상태를 저장하고 app.py가 다음 실행 시작 시 페이지를 바꾼다."""
    set_ctx(**values)
    st.session_state["_goto"] = page


# ─────────────────────────────────────────────────────────────────────────────
# 포맷터 · 한국어 조사
# ─────────────────────────────────────────────────────────────────────────────
def fmt_num(v: float | int | None, decimals: int = 0) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    return f"{v:,.{decimals}f}"


def fmt_metric(metric: str, v: float | int | None, unit: bool = True) -> str:
    m = METRICS[metric]
    s = fmt_num(v, m["decimals"])
    return f"{s}{m['unit']}" if unit and s != "–" else s


def fmt_signed(v: float, decimals: int = 0, unit: str = "") -> str:
    """st.metric delta용 (음수는 ASCII '-'로 시작해야 화살표가 아래로 향한다)."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    sign = "+" if v > 0 else ("-" if v < 0 else "±")
    return f"{sign}{abs(v):,.{decimals}f}{unit}"


def fmt_ratio(v: float, nat: float) -> str:
    if not nat or v is None or math.isnan(v):
        return "–"
    r = v / nat
    if r >= 1.995:
        return f"전국의 {r:.1f}배"
    if r >= 1.005:
        return f"전국보다 {(r - 1) * 100:.0f}% 높음"
    if r > 0.995:
        return "전국과 비슷"
    return f"전국보다 {(1 - r) * 100:.0f}% 낮음"


def josa(word: str, pair: str = "은/는") -> str:
    a, b = pair.split("/")
    ch = word.strip()[-1] if word.strip() else ""
    if "가" <= ch <= "힣":
        jong = (ord(ch) - 0xAC00) % 28
        has = jong != 0
        if pair == "으로/로" and jong == 8:  # ㄹ 받침 → '로'
            has = False
        return word + (a if has else b)
    return f"{word}{a}({b})"


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+\-.!|~$])")


def md_escape(text: str) -> str:
    """st.expander/st.markdown 라벨에 들어갈 원문의 마크다운·LaTeX 해석을 막는다."""
    return _MD_SPECIAL.sub(r"\\\1", str(text))


# ─────────────────────────────────────────────────────────────────────────────
# 전역 CSS
# ─────────────────────────────────────────────────────────────────────────────
_BASE_CSS = """
<style>
:root{
  --sd-navy:#1F3A5F; --sd-navy-2:#2B4C78; --sd-ink:#1B2430; --sd-ink2:#5B6B7F; --sd-ink3:#7C8899;
  --sd-hair:#E3E7EC; --sd-page:#F6F7F9; --sd-surface:#FFFFFF; --sd-soft:#F1F4F8;
  --sd-crimson:#B42841; --sd-amber:#E8A030; --sd-slate:#4A5FA8; --sd-teal:#3AA68F;
  --sd-a:#257DE0; --sd-b:#F47230;
}
[data-testid="stMainBlockContainer"]{max-width:1380px; padding-top:4.6rem; padding-left:2.4rem; padding-right:2.4rem; padding-bottom:5rem;}
[data-testid="stAppViewContainer"] h1, [data-testid="stAppViewContainer"] h2, [data-testid="stAppViewContainer"] h3{letter-spacing:-0.02em;}
[data-testid="stSidebar"]{border-right:1px solid var(--sd-hair);}
[data-testid="stSidebarUserContent"]{padding-top:0.6rem;}

/* 카드형 컨테이너 (key가 card 로 시작) */
[class*="st-key-card"]{background:var(--sd-surface); border-radius:14px;}
[class*="st-key-soft"]{background:var(--sd-soft); border-radius:14px;}
[data-testid="stMetric"]{background:var(--sd-surface);}
[data-testid="stMetricLabel"] p{font-weight:600; color:var(--sd-ink2);}
[data-testid="stMetricDeltaDescription"]{color:var(--sd-ink3);}
[data-testid="stExpander"] details{background:var(--sd-surface);}
[data-testid="stExpander"] summary p{font-weight:600;}
[data-testid="stPlotlyChart"]{background:transparent;}

/* 아이콘 (노션풍 선 아이콘 — Streamlit 내장 Material Symbols Rounded) */
.sd-mi{font-family:'Material Symbols Rounded'; font-weight:normal; font-style:normal; font-size:1.15em; line-height:1;
  display:inline-block; vertical-align:-0.18em; letter-spacing:normal; text-transform:none; white-space:nowrap;
  word-wrap:normal; direction:ltr; -webkit-font-feature-settings:'liga'; font-feature-settings:'liga';
  -webkit-font-smoothing:antialiased; font-variation-settings:'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 20;}

/* 비교 화면 A·B 색 표시 (라벨·버튼의 circle 아이콘을 채워서 계열색으로) */
.st-key-cmp_sel_a [data-testid="stWidgetLabel"] span[role="img"], .st-key-cmp_da [data-testid="stIconMaterial"]{color:var(--sd-a); font-variation-settings:'FILL' 1 !important;}
.st-key-cmp_sel_b [data-testid="stWidgetLabel"] span[role="img"], .st-key-cmp_db [data-testid="stIconMaterial"]{color:var(--sd-b); font-variation-settings:'FILL' 1 !important;}

/* 페이지 머리말 */
.sd-hero{padding:6px 0 4px 0;}
.sd-eyebrow{display:inline-flex; align-items:center; gap:8px; font-size:0.8rem; font-weight:700; color:var(--sd-navy);
  background:#E7EDF6; border-radius:999px; padding:4px 12px; letter-spacing:0.01em;}
.sd-eyebrow.sd-brand{font-size:0.86rem; padding:6px 16px 6px 12px; gap:9px;}
.sd-eyebrow.sd-brand .sd-mi{font-size:1.45rem;}
.sd-eyebrow.sd-brand .sd-brand-name{font-size:1.18rem; font-weight:800; letter-spacing:-0.01em; color:var(--sd-navy);}
.sd-eyebrow.sd-brand .sd-brand-sub{font-weight:600; color:var(--sd-ink2);}
/* 앱 아이콘 로고 — 기본(large)보다 크게 */
[data-testid="stSidebarHeader"]{height:auto; min-height:4.25rem; align-items:center;}
img[data-testid="stSidebarLogo"]{height:3.25rem !important; max-height:3.25rem !important; max-width:15.5rem !important;}
img[data-testid="stHeaderLogo"]{height:2.6rem !important; max-height:2.6rem !important;}
/* 홈 장식 그림 */
.sd-hero-art{display:flex; justify-content:center; align-items:center; height:100%;}
.sd-hero-art img{width:100%; max-width:230px; aspect-ratio:1/1; border-radius:50%;
  box-shadow:0 10px 28px rgba(31,58,95,.12); border:4px solid #fff;}
.sd-persona-head{display:flex; align-items:center; gap:12px; margin-bottom:8px;}
.sd-persona-head img{width:58px; height:58px; border-radius:50%; flex:none;
  border:2px solid var(--sd-hair); background:#fff;}
.sd-hero h1{font-size:2.05rem; line-height:1.25; font-weight:800; color:var(--sd-ink); margin:12px 0 6px 0; padding:0;}
.sd-hero p{font-size:1.02rem; color:var(--sd-ink2); margin:0; line-height:1.6;}
.sd-hero-row{display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px 18px; margin:12px 0 6px 0;}
.sd-hero-row h1{margin:0;}
.sd-howto{display:flex; flex-wrap:wrap; align-items:center; gap:6px; font-size:0.8rem; color:var(--sd-ink2);}
.sd-howto .sd-hs{display:inline-flex; align-items:center; gap:5px; background:#FFFFFF; border:1px solid var(--sd-hair);
  border-radius:999px; padding:3px 10px 3px 6px; cursor:help; white-space:nowrap;}
.sd-howto .sd-hs b{color:var(--sd-navy); font-weight:750;}
.sd-howto .sd-hn{display:inline-flex; align-items:center; justify-content:center; width:17px; height:17px; border-radius:50%;
  background:var(--sd-navy); color:#FFFFFF; font-size:0.68rem; font-weight:800;}
.sd-howto .sd-ha{color:var(--sd-ink3);}
.sd-section{display:flex; align-items:baseline; gap:10px; margin:6px 0 2px 0;}
.sd-section .sd-step{font-size:0.75rem; font-weight:800; color:#FFFFFF; background:var(--sd-navy); border-radius:6px; padding:2px 8px; letter-spacing:0.03em;}
.sd-section h3{font-size:1.22rem; font-weight:750; margin:0; padding:0; color:var(--sd-ink);}
.sd-section-desc{color:var(--sd-ink2); font-size:0.92rem; margin:2px 0 8px 0;}

/* 배지 */
.sd-badge{display:inline-flex; align-items:center; gap:6px; border-radius:999px; padding:3px 11px 3px 9px;
  font-weight:700; font-size:0.86rem; border:1px solid transparent; white-space:nowrap; line-height:1.4;}
.sd-badge .sd-dot{width:9px; height:9px; border-radius:50%; display:inline-block; box-shadow:0 0 0 2px #FFFFFF;}
.sd-badge.sd-lg{font-size:1rem; padding:6px 14px 6px 12px;}
.sd-chip{display:inline-flex; align-items:center; gap:5px; border-radius:6px; padding:2px 8px; font-size:0.78rem;
  font-weight:600; background:#EEF1F5; color:var(--sd-ink2); white-space:nowrap;}
.sd-chip.sd-up{background:#FBE9EC; color:#8E1B30;}
.sd-chip.sd-down{background:#E3F3EF; color:#12715F;}
.sd-chip.sd-flat{background:#EEF1F5; color:#4A5568;}

/* 진단 리포트 */
.sd-report-head{display:flex; flex-wrap:wrap; align-items:center; gap:10px 12px;}
.sd-report-head .sd-name{font-size:1.55rem; font-weight:800; color:var(--sd-ink); letter-spacing:-0.02em;}
.sd-report-head .sd-year{font-size:0.86rem; color:var(--sd-ink3); font-weight:600;}
.sd-comment{border-radius:12px; padding:12px 14px; margin:10px 0 4px 0; font-size:0.98rem; line-height:1.6; color:var(--sd-ink);}
.sd-comment b{font-weight:750;}
.sd-mrow{display:grid; grid-template-columns:minmax(0,1fr) auto; column-gap:12px; row-gap:4px; padding:11px 0; border-top:1px solid var(--sd-hair);}
.sd-mrow:first-child{border-top:none;}
.sd-mlabel{font-size:0.9rem; font-weight:650; color:var(--sd-ink2);}
.sd-mvalue{font-size:1.28rem; font-weight:800; color:var(--sd-ink); text-align:right; font-variant-numeric:tabular-nums;}
.sd-mvalue small{font-size:0.8rem; font-weight:600; color:var(--sd-ink2); margin-left:2px;}
.sd-msub{grid-column:1 / span 2; display:flex; flex-wrap:wrap; gap:6px 10px; align-items:center; font-size:0.8rem; color:var(--sd-ink2);}
.sd-meter{grid-column:1 / span 2; position:relative; height:26px; margin-top:2px;}
.sd-meter .sd-track{position:absolute; left:0; right:0; top:9px; height:8px; border-radius:4px; background:#E8ECF1;}
.sd-meter .sd-fill{position:absolute; left:0; top:9px; height:8px; border-radius:4px;}
.sd-meter .sd-nat{position:absolute; top:3px; width:2px; height:20px; background:#3D4756; border-radius:1px;}
.sd-meter .sd-natlbl{position:absolute; top:-1px; font-size:0.68rem; color:var(--sd-ink2); transform:translateX(-50%); white-space:nowrap; display:none;}
.sd-smallnote{font-size:0.78rem; color:var(--sd-ink3);}

/* KPI 보조 */
.sd-kpi-foot{font-size:0.78rem; color:var(--sd-ink3); margin-top:-4px;}

/* 위험유형 범례/요약 타일 */
.sd-legend{display:flex; flex-wrap:wrap; gap:8px 10px; align-items:center; margin:2px 0 6px 0;}
.sd-legend .sd-li{display:inline-flex; align-items:center; gap:6px; font-size:0.84rem; color:var(--sd-ink); font-weight:600;
  background:#FFFFFF; border:1px solid var(--sd-hair); border-radius:999px; padding:3px 10px 3px 8px;}
.sd-legend .sd-sw{width:12px; height:12px; border-radius:3px; display:inline-block;}
.sd-legend .sd-n{color:var(--sd-ink2); font-weight:600; font-variant-numeric:tabular-nums;}
.sd-risk-tiles{display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:10px;}
.sd-risk-tile{border-radius:12px; padding:12px 14px; border:1px solid var(--sd-hair); background:#FFFFFF; position:relative; overflow:hidden;}
.sd-risk-tile .sd-bar{position:absolute; left:0; top:0; bottom:0; width:5px;}
.sd-risk-tile .t1{font-size:0.86rem; font-weight:750;}
.sd-risk-tile .t2{font-size:1.65rem; font-weight:800; color:var(--sd-ink); font-variant-numeric:tabular-nums; margin-top:2px;}
.sd-risk-tile .t2 small{font-size:0.85rem; color:var(--sd-ink2); font-weight:600; margin-left:3px;}
.sd-risk-tile .t3{font-size:0.78rem; color:var(--sd-ink2); margin-top:2px;}
@media (max-width: 900px){ .sd-risk-tiles{grid-template-columns:repeat(2, minmax(0,1fr));} }

/* 페르소나 카드 */
.sd-persona{font-size:0.9rem; color:var(--sd-ink2); line-height:1.55; min-height:3.1em;}
.sd-persona-title{font-size:1.06rem; font-weight:750; color:var(--sd-ink); margin-bottom:4px;}

/* 흐름 단계 */
.sd-flow{display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:12px;}
.sd-flow .sd-f{background:#FFFFFF; border:1px solid var(--sd-hair); border-radius:14px; padding:14px 16px;}
.sd-flow .sd-fn{font-size:0.74rem; font-weight:800; color:var(--sd-navy); letter-spacing:0.04em;}
.sd-flow .sd-ft{font-size:1.02rem; font-weight:750; color:var(--sd-ink); margin:4px 0 4px 0;}
.sd-flow .sd-fd{font-size:0.86rem; color:var(--sd-ink2); line-height:1.55;}
@media (max-width: 900px){ .sd-flow{grid-template-columns:1fr;} }

/* FAQ */
.sd-faq-meta{display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px;}
.sd-faq-answer{white-space:pre-wrap; line-height:1.75; font-size:0.96rem; color:var(--sd-ink); background:#F8FAFC;
  border:1px solid var(--sd-hair); border-radius:10px; padding:12px 14px;}
.sd-faq-answer mark, .sd-hl mark{background:#FDE7B0; color:inherit; padding:0 2px; border-radius:3px;}
.sd-faq-foot{display:flex; flex-wrap:wrap; justify-content:space-between; gap:6px; margin-top:8px; font-size:0.8rem; color:var(--sd-ink3);}
.sd-faq-foot a{color:#1F5FA8; font-weight:600; text-decoration:none;}
.sd-faq-foot a:hover{text-decoration:underline;}
.sd-mask{background:#EEF1F5; color:#4A5568; border-radius:4px; padding:0 4px; font-size:0.86em; font-weight:600;}

/* 비교 카드 */
.sd-vs{display:grid; grid-template-columns:minmax(0,1fr) auto minmax(0,1fr); gap:12px; align-items:stretch;}
.sd-vs .sd-side{background:#FFFFFF; border:1px solid var(--sd-hair); border-radius:14px; padding:14px 16px; position:relative;}
.sd-vs .sd-side:before{content:""; position:absolute; left:14px; right:14px; top:0; height:4px; border-radius:0 0 4px 4px;}
.sd-vs .sd-side.a:before{background:var(--sd-a);} .sd-vs .sd-side.b:before{background:var(--sd-b);}
.sd-vs .sd-tag{font-size:0.74rem; font-weight:800; letter-spacing:0.05em; color:var(--sd-ink2);}
.sd-vs .sd-nm{font-size:1.35rem; font-weight:800; color:var(--sd-ink); margin:2px 0 6px 0;}
.sd-vs .sd-mid{display:flex; align-items:center; justify-content:center; font-weight:800; color:var(--sd-ink3); font-size:1rem;}
.sd-vs .sd-kv{display:flex; flex-wrap:wrap; gap:4px 14px; margin-top:8px; font-size:0.84rem; color:var(--sd-ink2);}
.sd-vs .sd-kv b{color:var(--sd-ink); font-variant-numeric:tabular-nums;}
@media (max-width: 900px){ .sd-vs{grid-template-columns:1fr;} .sd-vs .sd-mid{display:none;} }

/* 인사이트 리스트 */
.sd-insights{margin:4px 0 0 0; padding:0; list-style:none;}
.sd-insights li{position:relative; padding:7px 0 7px 22px; border-top:1px dashed var(--sd-hair); font-size:0.95rem; line-height:1.6; color:var(--sd-ink);}
.sd-insights li:first-child{border-top:none;}
.sd-insights li:before{content:"▸"; position:absolute; left:4px; top:7px; color:var(--sd-navy); font-weight:800;}

/* 표 아래 출처 */
.sd-source{font-size:0.76rem; color:var(--sd-ink3); margin-top:-2px;}

/* 사이드바 */
.sd-side-title{font-size:0.74rem; font-weight:800; color:var(--sd-ink3); letter-spacing:0.06em; margin:4px 0 6px 0;}
.sd-status{display:flex; gap:8px; align-items:flex-start; font-size:0.84rem; color:var(--sd-ink2); line-height:1.5;}
.sd-status .sd-led{width:9px; height:9px; border-radius:50%; margin-top:6px; flex:none;}
.sd-foot{font-size:0.74rem; color:var(--sd-ink3); line-height:1.6;}
</style>
"""

_BIG_CSS = """
<style>
html{font-size:18.5px !important;}
.sd-hero h1{font-size:2.25rem;}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li{font-size:1.04rem;}
</style>
"""


@st.cache_data(show_spinner=False)
def asset_uri(name: str) -> str:
    """ui/assets 안의 그림을 st.html에서 쓸 수 있는 data URI로 바꾼다."""
    import base64
    from common import paths
    data = (paths.ASSETS_DIR / name).read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode()


def inject_css(big_text: bool = False) -> None:
    st.html(_BASE_CSS + (_BIG_CSS if big_text else ""))


# ─────────────────────────────────────────────────────────────────────────────
# 머리말 · 섹션
# ─────────────────────────────────────────────────────────────────────────────
def mi(name: str, color: str | None = None, size: str | None = None) -> str:
    """Material Symbols(노션풍 선 아이콘) 한 글자. st.html 안에서 쓴다 — 위젯 라벨에는 ':material/이름:' 문법."""
    style = ";".join(x for x in (f"color:{color}" if color else "", f"font-size:{size}" if size else "") if x)
    attr = f' style="{style}"' if style else ""
    return f'<span class="sd-mi" aria-hidden="true"{attr}>{name}</span>'


def hero(title: str, subtitle: str = "", eyebrow: str = "", icon: str = "", aside: str = "", brand: str = "") -> None:
    """페이지 머리말. icon=eyebrow 앞 Material 아이콘 이름, aside=제목 오른쪽에 붙일 작은 HTML,
    brand=프로젝트 이름 (홈에서만 — eyebrow보다 크게 보여 준다)."""
    if brand:
        sub_eb = f'<span class="sd-brand-sub">{esc(eyebrow)}</span>' if eyebrow else ""
        eb = (f'<span class="sd-eyebrow sd-brand">{mi(icon) if icon else ""}'
              f'<span class="sd-brand-name">{esc(brand)}</span>{sub_eb}</span>')
    else:
        eb = f'<span class="sd-eyebrow">{mi(icon) if icon else ""}{esc(eyebrow)}</span>' if eyebrow else ""
    sub = f"<p>{subtitle}</p>" if subtitle else ""
    head = (f'<div class="sd-hero-row"><h1>{esc(title)}</h1>{aside}</div>' if aside else f"<h1>{esc(title)}</h1>")
    st.html(f'<div class="sd-hero">{eb}{head}{sub}</div>')


def howto_steps(steps: list[tuple[str, str, str]]) -> str:
    """제목 옆 한 줄 사용 순서. steps = [(아이콘, 짧은 이름, 마우스를 올리면 보이는 설명)]."""
    parts = []
    for i, (icon, name, tip) in enumerate(steps, 1):
        if i > 1:
            parts.append('<span class="sd-ha">›</span>')
        parts.append(f'<span class="sd-hs" title="{esc(tip)}"><span class="sd-hn">{i}</span>{mi(icon)}<b>{esc(name)}</b></span>')
    return f'<div class="sd-howto" aria-label="이렇게 활용하세요">{"".join(parts)}</div>'


def section(title: str, desc: str = "", step: str = "") -> None:
    s = f'<span class="sd-step">{esc(step)}</span>' if step else ""
    d = f'<div class="sd-section-desc">{desc}</div>' if desc else ""
    st.html(f'<div class="sd-section">{s}<h3>{esc(title)}</h3></div>{d}')


# ─────────────────────────────────────────────────────────────────────────────
# 배지
# ─────────────────────────────────────────────────────────────────────────────
def risk_badge(code: str, large: bool = False, with_axis: bool = False) -> str:
    r = RISK_TYPES[code]
    axis = f'<span style="font-weight:600;opacity:.85">· {esc(r["axis"])}</span>' if with_axis else ""
    return (f'<span class="sd-badge{" sd-lg" if large else ""}" style="background:{r["tint"]};color:{r["ink"]};'
            f'border-color:{r["color"]}55"><span class="sd-dot" style="background:{r["color"]}"></span>'
            f'{mi(r["mi"])} {esc(r["label"])}{axis}</span>')


def stage_badge(code: str) -> str:
    s = STAGES.get(code)
    if not s:
        return ""
    return f'<span class="sd-chip" style="background:#E7EDF6;color:{NAVY}">{mi(s["mi"])} {code} · {esc(s["short"])}</span>'


def chip(text: str, kind: str = "") -> str:
    return f'<span class="sd-chip{(" sd-" + kind) if kind else ""}">{esc(text)}</span>'


def compare_chip(v: float, nat: float, higher_is_bad: bool = True) -> str:
    if v is None or nat is None or (isinstance(v, float) and math.isnan(v)) or not nat:
        return ""
    r = v / nat
    if 0.995 < r < 1.005:
        return chip("● 전국 평균 수준", "flat")
    up = r > 1
    kind = ("up" if up else "down") if higher_is_bad else ("down" if up else "up")
    return chip(("▲ " if up else "▼ ") + fmt_ratio(v, nat), kind)


def risk_legend(counts: dict[str, int] | None = None, codes: Iterable[str] | None = None) -> str:
    items = []
    for code in (codes or RISK_TYPES):
        r = RISK_TYPES[code]
        n = f' <span class="sd-n">{counts.get(code, 0)}곳</span>' if counts is not None else ""
        items.append(f'<span class="sd-li"><span class="sd-sw" style="background:{r["color"]}"></span>'
                     f'{mi(r["mi"])} {esc(r["label"])}{n}</span>')
    return f'<div class="sd-legend">{"".join(items)}</div>'


def risk_tiles(counts: dict[str, int], prev: dict[str, int] | None = None, total: int = 229) -> str:
    out = []
    for code, r in RISK_TYPES.items():
        n = counts.get(code, 0)
        d = ""
        if prev is not None:
            dv = n - prev.get(code, 0)
            d = f" · 전년 대비 {'+' if dv > 0 else ''}{dv}곳" if dv else " · 전년과 같음"
        out.append(f'<div class="sd-risk-tile"><div class="sd-bar" style="background:{r["color"]}"></div>'
                   f'<div class="t1" style="color:{r["ink"]}">{mi(r["mi"])} {esc(r["label"])}</div>'
                   f'<div class="t2">{n}<small>곳 · {n / total * 100:.0f}%</small></div>'
                   f'<div class="t3">{esc(r["axis"])}{d}</div></div>')
    return f'<div class="sd-risk-tiles">{"".join(out)}</div>'


# ─────────────────────────────────────────────────────────────────────────────
# 진단 지표 행 (값 · 전국 평균 대비 · 순위 · 위치 미터)
# ─────────────────────────────────────────────────────────────────────────────
def metric_row(metric: str, value: float, nat: float | None, rank: int | None, n: int, scale_max: float,
               higher_is_bad: bool = True, note: str = "") -> str:
    m = METRICS[metric]
    val = fmt_num(value, m["decimals"])
    pieces = []
    if nat is not None:
        pieces.append(compare_chip(value, nat, higher_is_bad))
        pieces.append(f'<span>전국 평균 <b style="color:{INK}">{fmt_num(nat, m["decimals"])}{m["unit"]}</b></span>')
    if rank is not None:
        pieces.append(f'<span>{n}곳 중 <b style="color:{INK}">{rank}위</b> (높은 순)</span>')
    if note:
        pieces.append(f'<span class="sd-smallnote">{esc(note)}</span>')
    meter = ""
    if scale_max and value is not None and not (isinstance(value, float) and math.isnan(value)):
        w = max(0.0, min(1.0, value / scale_max)) * 100
        fill = NAVY
        nat_html = ""
        if nat is not None:
            nx = max(0.0, min(1.0, nat / scale_max)) * 100
            nat_html = f'<div class="sd-nat" style="left:calc({nx:.2f}% - 1px)" title="전국 평균"></div>'
        meter = (f'<div class="sd-meter" aria-hidden="true"><div class="sd-track"></div>'
                 f'<div class="sd-fill" style="width:{w:.2f}%;background:{fill}"></div>{nat_html}</div>')
    return (f'<div class="sd-mrow"><div class="sd-mlabel">{esc(m["label"])}</div>'
            f'<div class="sd-mvalue">{val}<small>{m["unit"]}</small></div>'
            f'<div class="sd-msub">{"".join(pieces)}</div>{meter}</div>')


# ─────────────────────────────────────────────────────────────────────────────
# FAQ 카드
# ─────────────────────────────────────────────────────────────────────────────
_MASK_RE = re.compile(r"\[(연락처|이메일) 마스킹\]")


def _highlight(text_escaped: str, terms: list[str]) -> str:
    terms = [t for t in terms if t and len(t.strip()) >= 1]
    if not terms:
        return text_escaped
    pat = re.compile("|".join(re.escape(html.escape(t.strip())) for t in sorted(terms, key=len, reverse=True)), re.I)
    return pat.sub(lambda m: f"<mark>{m.group(0)}</mark>", text_escaped)


def faq_body_html(row: Any, terms: list[str] | None = None, show_stage: bool = True) -> str:
    terms = terms or []
    ans = esc(row["answer_masked"])
    ans = _highlight(ans, terms)
    ans = _MASK_RE.sub(lambda m: f'<span class="sd-mask">{mi("lock")} {m.group(1)} 마스킹</span>', ans)
    meta = []
    if show_stage:
        meta.append(stage_badge(row["stage_code"]))
    meta.append(f'<span class="sd-chip">{mi("apartment")} {esc(row["company"])}</span>')
    meta.append(chip("공공 · BS4" if row["crawl_type"] == "BS4" else "제조사 · Selenium"))
    if row.get("category"):
        meta.append(chip(f"분류 · {row['category']}"))
    url = str(row.get("source_url") or "")
    link = (f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">원문 출처 바로가기 ↗</a>'
            if url.startswith("http") else "")
    collected = str(row.get("collected_at") or "")[:10]
    foot = f'<span>수집일 {esc(collected)} · {esc(row["faq_id"])}</span>{link}'
    return (f'<div class="sd-faq-meta">{"".join(meta)}</div><div class="sd-faq-answer">{ans}</div>'
            f'<div class="sd-faq-foot">{foot}</div>')


def faq_card(row: Any, terms: list[str] | None = None, expanded: bool = False, key: str | None = None,
             show_stage: bool = True) -> None:
    icon = f':material/{STAGES.get(row["stage_code"], {}).get("mi", "forum")}:'
    label = md_escape(row["question"])
    with st.expander(label, expanded=expanded, icon=icon, key=key):
        st.html(faq_body_html(row, terms, show_stage))


# ─────────────────────────────────────────────────────────────────────────────
# 기타
# ─────────────────────────────────────────────────────────────────────────────
def insight_list(items: list[str]) -> str:
    return '<ul class="sd-insights">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def source_note(text: str) -> None:
    st.html(f'<div class="sd-source">{text}</div>')


def plotly_config(filename: str = "우리동네건강검진_chart") -> dict:
    return {
        "displaylogo": False,
        "responsive": True,
        "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines", "hoverCompareCartesian",
                                   "hoverClosestCartesian"],
        "toImageButtonOptions": {"format": "png", "filename": filename, "scale": 2},
    }


def ink(text: str, color: str = INK, weight: int = 700) -> str:
    return f'<b style="color:{color};font-weight:{weight}">{esc(text)}</b>'


TEXT_COLORS = {"ink": INK, "ink2": INK_2, "teal": TEAL_INK, "crimson": "#B42841", "amber": "#9A5B00"}
