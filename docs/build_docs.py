"""설계 문서 빌드: ERD 이미지(PNG) 와 DB 설계서 PDF 를 만든다.

  1) docs/erd/*.mmd (Mermaid)  →  docs/images/<같은 이름>.png
  2) docs/DB_설계서.md          →  docs/DB_설계서.pdf   (이미지 포함, A4)

headless Chrome(Selenium)에서 marked.js · mermaid.js(CDN)로 그린 뒤 캡처·PDF 인쇄합니다.
그래서 Chrome 과 인터넷 연결(스크립트 CDN)이 필요합니다. 별도 설치 도구(pandoc, mmdc 등)는 필요 없습니다.

사용법 (프로젝트 루트에서)
  python docs/build_docs.py            # ERD PNG + PDF
  python docs/build_docs.py --erd      # ERD PNG 만
  python docs/build_docs.py --pdf      # PDF 만 (이미 있는 PNG 사용)
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import tempfile
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

DOCS = Path(__file__).resolve().parent
ERD_DIR = DOCS / "erd"
IMG_DIR = DOCS / "images"
MD_FILE = DOCS / "DB_설계서.md"
PDF_FILE = DOCS / "DB_설계서.pdf"

MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"
MARKED = "https://cdn.jsdelivr.net/npm/marked@15/marked.min.js"
FONT = "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css"

MERMAID_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="{font}">
<style>body{{margin:0;padding:24px;background:#fff;font-family:Pretendard,'Malgun Gothic',sans-serif}}</style>
<script src="{mermaid}"></script></head><body>
<pre class="mermaid">{src}</pre>
<script>
mermaid.initialize({{startOnLoad:false, theme:'neutral', fontFamily:"Pretendard, 'Malgun Gothic', sans-serif",
  er:{{layoutDirection:'TB', minEntityWidth:110, fontSize:14}}}});
Promise.all(['400 14px Pretendard','600 14px Pretendard'].map(f=>document.fonts.load(f,'가A'))).then(()=>document.fonts.ready)
  .then(()=>mermaid.run()).then(()=>document.body.dataset.done='1').catch(e=>{{document.body.dataset.done='err:'+(e.message||e.str||JSON.stringify(e))}});
</script></body></html>"""

DOC_PAGE = """<!doctype html><html><head><meta charset="utf-8"><base href="{base}">
<link rel="stylesheet" href="{font}">
<style>
@page {{ size: A4; margin: 16mm 14mm; }}
body {{ font-family: Pretendard, 'Malgun Gothic', sans-serif; color:#1d2733; font-size:10.5pt; line-height:1.6; }}
h1 {{ font-size:20pt; border-bottom:3px solid #12715F; padding-bottom:6px; }}
h2 {{ font-size:14.5pt; color:#12715F; margin-top:26px; border-bottom:1px solid #d5dde5; padding-bottom:3px; }}
h2, h3 {{ break-after: avoid; }}
h3 {{ font-size:12pt; margin-top:18px; }}
table {{ border-collapse:collapse; width:100%; margin:8px 0; font-size:9.3pt; break-inside:auto; }}
tr {{ break-inside: avoid; }}
th, td {{ border:1px solid #c5ccd5; padding:4px 6px; vertical-align:top; }}
th {{ background:#eef3f6; }}
code {{ font-family: Consolas, monospace; font-size:9pt; background:#f3f5f7; padding:0 3px; border-radius:3px; }}
pre code {{ display:block; padding:8px; white-space:pre-wrap; }}
img {{ max-width:100%; display:block; margin:10px auto; border:1px solid #e3e8ee; break-inside:avoid; }}
a {{ color:#12715F; text-decoration:none; }}
@page land {{ size: A4 landscape; margin: 10mm; }}
.erd-page {{ page: land; break-before: page; break-after: page; text-align:center; }}
.erd-page img {{ max-height: 175mm; width:auto; max-width:100%; border:none; }}
.erd-page .cap {{ font-size:9pt; color:#5b6b7f; }}
.cover {{ color:#5b6b7f; font-size:9.5pt; margin-bottom:12px; }}
</style>
<script src="{marked}"></script></head><body>
<div id="doc"></div>
<script>
const md = {md};
document.getElementById('doc').innerHTML = marked.parse(md);
document.querySelectorAll('img').forEach(img => {{   // ERD 그림은 가로 페이지 한 장에 크게
  if (!/ERD/.test(img.alt)) return;
  const p = img.closest('p') || img; p.classList.add('erd-page');
  const c = document.createElement('div'); c.className = 'cap'; c.textContent = img.alt; p.appendChild(c);
}});
Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => {{ i.onload = i.onerror = r; }})))
  .then(() => document.body.dataset.done = '1');
</script></body></html>"""


def make_driver() -> webdriver.Chrome:
    opts = webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1800,1400")
    opts.add_argument("--force-device-scale-factor=2")
    opts.add_argument("--allow-file-access-from-files")
    return webdriver.Chrome(options=opts)


def _wait_done(driver, timeout: int = 60) -> str:
    WebDriverWait(driver, timeout).until(lambda d: d.find_element(By.TAG_NAME, "body").get_attribute("data-done"))
    return driver.find_element(By.TAG_NAME, "body").get_attribute("data-done")


def build_erd(driver) -> list[Path]:
    """docs/erd/*.mmd → docs/images/*.png (SVG 영역만 캡처)."""
    IMG_DIR.mkdir(exist_ok=True)
    out = []
    for mmd in sorted(ERD_DIR.glob("*.mmd")):
        page = MERMAID_PAGE.format(font=FONT, mermaid=MERMAID, src=html.escape(mmd.read_text(encoding="utf-8")))
        tmp = Path(tempfile.gettempdir()) / f"_erd_{mmd.stem}.html"
        tmp.write_text(page, encoding="utf-8")
        driver.get(tmp.as_uri())
        state = _wait_done(driver)
        if state != "1":
            raise RuntimeError(f"{mmd.name} 렌더링 실패: {state}")
        time.sleep(0.5)
        svg = driver.find_element(By.CSS_SELECTOR, "pre.mermaid svg")
        w, h = driver.execute_script(
            "const r=arguments[0].getBoundingClientRect(); return [Math.ceil(r.right)+24, Math.ceil(r.bottom)+24];", svg)
        driver.set_window_size(max(w, 600) + 40, max(h, 400) + 160)
        time.sleep(0.5)
        png = IMG_DIR / f"{mmd.stem}.png"
        svg.screenshot(str(png))
        driver.set_window_size(1800, 1400)
        out.append(png)
        print(f"  ERD: {png.relative_to(DOCS.parent)}")
    return out


def build_pdf(driver) -> Path:
    md = MD_FILE.read_text(encoding="utf-8")
    page = DOC_PAGE.format(base=DOCS.as_uri() + "/", font=FONT, marked=MARKED, md=json.dumps(md, ensure_ascii=False))
    tmp = DOCS / "_build_tmp.html"          # 상대 경로 이미지를 읽으려고 docs/ 안에 잠깐 만든다
    tmp.write_text(page, encoding="utf-8")
    try:
        driver.get(tmp.as_uri())
        _wait_done(driver)
        time.sleep(1.0)
        pdf = driver.execute_cdp_cmd("Page.printToPDF", {
            "printBackground": True, "preferCSSPageSize": True,
            "displayHeaderFooter": True,
            "headerTemplate": "<div></div>",
            "footerTemplate": "<div style='font-size:8px;width:100%;text-align:center;color:#888'>"
                              "SilverDrive Korea — DB 설계서 · <span class='pageNumber'></span> / "
                              "<span class='totalPages'></span></div>",
        })
    finally:
        tmp.unlink(missing_ok=True)
    PDF_FILE.write_bytes(base64.b64decode(pdf["data"]))
    print(f"  PDF: {PDF_FILE.relative_to(DOCS.parent)}")
    return PDF_FILE


def main() -> int:
    ap = argparse.ArgumentParser(description="ERD PNG · DB 설계서 PDF 빌드")
    ap.add_argument("--erd", action="store_true", help="ERD PNG 만")
    ap.add_argument("--pdf", action="store_true", help="PDF 만")
    args = ap.parse_args()
    do_erd = args.erd or not args.pdf
    do_pdf = args.pdf or not args.erd
    driver = make_driver()
    try:
        if do_erd:
            build_erd(driver)
        if do_pdf:
            build_pdf(driver)
    finally:
        driver.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
