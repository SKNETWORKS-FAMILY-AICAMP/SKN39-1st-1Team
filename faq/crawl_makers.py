"""제조사(현대자동차·기아) 고객센터 FAQ 수집기 (Selenium).

두 사이트 모두 Vue 로 화면을 그리는 동적 페이지라 requests + BeautifulSoup 로는 질문 목록이 보이지 않습니다.
그래서 실제 브라우저(Chrome, headless)를 Selenium 으로 띄워 검색·탭 클릭·펼치기를 한 뒤 화면에서 읽습니다.
공공기관 FAQ(TS 한국교통안전공단)는 정적 페이지라 faq/crawl_kotsa.py (BeautifulSoup) 로 수집합니다.

  현대자동차  https://www.hyundai.com/kr/ko/e/customer/center/faq
              검색창(input.el-input__inner)에 키워드 입력 → 결과 목록(div.list-item)
              → 질문 버튼(button.list-title)을 눌러야 답변(div.conts)이 나타남
  기아        https://www.kia.com/kr/customer-service/center/faq
              상단 탭(button.tabs__btn) 클릭 → (하위 탭) → 아코디언(div.cmp-accordion__item)
              답변은 접힌 상태로 DOM 에 있으므로 textContent 로 읽음

수집 원칙 (docs/기획/크롤링약관.png 체크리스트, faq/crawl_kotsa.py 와 같음)
  ✔ robots.txt 확인        수집 전 robots.txt 로 FAQ 경로 허용 여부 확인 (거부되면 중단)
  ✔ 요청 간격               동작 사이 대기(기본 1초), 키워드·탭당 최대 페이지 제한
  ✔ 개인정보 미수집         공개 FAQ 질문·답변만 수집 (연락처 마스킹은 faq/preprocess.py)
  ✔ 출처·수집 시각 저장     행마다 source_url · collected_at 기록

사용법 (프로젝트 루트에서, Chrome 설치 필요 · selenium 4.6+ 는 드라이버를 자동으로 받음)
  python -m faq.crawl_makers                          # 기본 키워드·탭 → data/raw/faq/maker_faq.csv
  python -m faq.crawl_makers --site hyundai --keywords 에어백 경고등
  python -m faq.crawl_makers --site kia --tabs "차량 정비"
  python -m faq.crawl_makers --show                   # 브라우저 창을 띄워서 동작 확인

결과 컬럼은 data/원본/FAQ/ 의 제조사 FAQ CSV 와 같습니다
(faq_id, company, category_code, category, page_number, question, answer, source_url, collected_at).
data/원본/, data/정제완료/ 는 건드리지 않습니다 (기본 저장 위치는 data/raw/faq/).
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib import robotparser

import requests
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import paths  # noqa: E402

FIELDS = ["faq_id", "company", "category_code", "category", "page_number", "question", "answer", "source_url",
          "collected_at"]
USER_AGENT = "Mozilla/5.0 (compatible; SKN-SilverDrive-FAQ-Crawler/1.0; educational project)"

HYUNDAI_URL = "https://www.hyundai.com/kr/ko/e/customer/center/faq"
KIA_URL = "https://www.kia.com/kr/customer-service/center/faq"

# 고령 운전자 안전과 관련된 검색어 (data/원본/FAQ/현대자동차_*.csv 와 같은 주제)
HYUNDAI_KEYWORDS = ["에어백", "충돌", "보조", "센서", "안전", "타이어", "주차", "시동", "긴급", "경고등"]
# 기아는 검색 대신 탭으로 분류됨: (탭, 하위 탭 또는 None)
# 하위 탭(cmp-faq-search-tab__sub-btn)은 사이트 개편에 따라 바뀜 (2026-12 기준: 전체 · 일반)
KIA_TABS = [("차량 정비", None), ("TOP 10", None)]

DELAY_SEC = 1.0
WAIT_SEC = 15
MAX_PAGES = 3


def robots_allows(url: str) -> bool:
    """robots.txt 가 URL 을 허용하는지. robots.txt 를 못 읽으면 보수적으로 False."""
    site = "/".join(url.split("/")[:3])
    rp = robotparser.RobotFileParser()
    try:
        resp = requests.get(site + "/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  robots.txt 확인 실패({e}) → 수집하지 않습니다")
        return False
    rp.parse(resp.text.splitlines())
    return rp.can_fetch(USER_AGENT, url)


def make_driver(show: bool = False) -> webdriver.Chrome:
    opts = webdriver.ChromeOptions()
    if not show:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1400,1000")
    opts.add_argument("--lang=ko-KR")
    opts.add_argument(f"--user-agent={USER_AGENT}")
    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(60)
    return driver


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ── 현대자동차: 검색 → 목록 → 질문 클릭 → 답변 ─────────────────────────────────────

def _hyundai_page_rows(driver, keyword: str, page: int) -> list[dict]:
    rows = []
    items = driver.find_elements(By.CSS_SELECTOR, "div.list-wrap div.list-item")
    for i in range(len(items)):
        item = driver.find_elements(By.CSS_SELECTOR, "div.list-wrap div.list-item")[i]
        title_btn = item.find_element(By.CSS_SELECTOR, "button.list-title")
        category = clean(item.find_element(By.CSS_SELECTOR, ".list-category").get_attribute("textContent")) \
            if item.find_elements(By.CSS_SELECTOR, ".list-category") else ""
        content = clean(item.find_element(By.CSS_SELECTOR, ".list-content").get_attribute("textContent"))
        question = f"{category} {content}".strip()
        if not item.find_elements(By.CSS_SELECTOR, "div.conts"):        # 이미 펼쳐진 항목은 다시 누르지 않음
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", title_btn)
            driver.execute_script("arguments[0].click();", title_btn)   # 펼치기 → div.conts 생성
        try:
            WebDriverWait(driver, WAIT_SEC).until(
                lambda d, el=item: el.find_elements(By.CSS_SELECTOR, "div.conts"))
            answer = clean(item.find_element(By.CSS_SELECTOR, "div.conts").get_attribute("textContent"))
        except TimeoutException:
            answer = ""
        rows.append({"company": "현대자동차", "category_code": "VEHICLE_SAFETY", "category": keyword,
                     "page_number": page, "question": question, "answer": answer,
                     "source_url": HYUNDAI_URL, "collected_at": now()})
        time.sleep(DELAY_SEC / 2)
    return rows


def crawl_hyundai(driver, keywords: list[str], max_pages: int = MAX_PAGES) -> list[dict]:
    rows: list[dict] = []
    for kw in keywords:
        driver.get(HYUNDAI_URL)
        box = WebDriverWait(driver, WAIT_SEC).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input.el-input__inner")))
        box.clear()
        box.send_keys(kw)
        box.send_keys(Keys.ENTER)
        try:
            WebDriverWait(driver, WAIT_SEC).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.list-wrap div.list-item")))
        except TimeoutException:
            print(f"  [현대] '{kw}' 검색 결과 없음")
            continue
        time.sleep(DELAY_SEC)
        for page in range(1, max_pages + 1):
            got = _hyundai_page_rows(driver, kw, page)
            rows += got
            print(f"  [현대] '{kw}' {page}쪽 {len(got)}건")
            nxt = [b for b in driver.find_elements(By.CSS_SELECTOR, "ul.el-pager li.number button")
                   if b.text.strip() == str(page + 1)]
            if not nxt:
                break
            driver.execute_script("arguments[0].click();", nxt[0])
            time.sleep(DELAY_SEC * 2)
    return rows


# ── 기아: 탭 → (하위 탭) → 아코디언 ───────────────────────────────────────────────

def _click_button_text(driver, text: str) -> bool:
    """화면에 보이는 버튼 중 글자가 text 인 것을 누름."""
    xpath = f"//button[normalize-space(.)='{text}'] | //a[normalize-space(.)='{text}']"
    for el in driver.find_elements(By.XPATH, xpath):
        if el.is_displayed():
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            driver.execute_script("arguments[0].click();", el)
            return True
    return False


def _kia_page_rows(driver, category: str, page: int) -> list[dict]:
    rows = []
    for item in driver.find_elements(By.CSS_SELECTOR, "div.cmp-accordion__item"):
        try:
            q = clean(item.find_element(By.CSS_SELECTOR, ".cmp-accordion__title").get_attribute("textContent"))
            a = clean(item.find_element(By.CSS_SELECTOR, ".cmp-accordion__panel").get_attribute("textContent"))
        except NoSuchElementException:
            continue
        if q:
            rows.append({"company": "기아", "category_code": "VEHICLE_MAINTENANCE", "category": category,
                         "page_number": page, "question": q, "answer": a,
                         "source_url": KIA_URL, "collected_at": now()})
    return rows


def crawl_kia(driver, tabs: list[tuple[str, str | None]], max_pages: int = MAX_PAGES) -> list[dict]:
    rows: list[dict] = []
    for tab, sub in tabs:
        driver.get(KIA_URL)
        WebDriverWait(driver, WAIT_SEC).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "button.tabs__btn")))
        time.sleep(DELAY_SEC)
        if not _click_button_text(driver, tab):
            print(f"  [기아] '{tab}' 탭을 찾지 못함")
            continue
        time.sleep(DELAY_SEC * 2)
        category = tab
        if sub:
            if not _click_button_text(driver, sub):
                print(f"  [기아] '{tab} > {sub}' 하위 탭을 찾지 못함")
                continue
            category = f"{tab} - {sub}"
            time.sleep(DELAY_SEC * 2)
        for page in range(1, max_pages + 1):
            got = _kia_page_rows(driver, category, page)
            rows += got
            print(f"  [기아] '{category}' {page}쪽 {len(got)}건")
            nxt = [a for a in driver.find_elements(By.CSS_SELECTOR, "ul.paging-list li a")
                   if a.text.strip() == str(page + 1)]
            if not nxt:                                                  # 번호가 안 보이면 '다음' 버튼
                nxt = [b for b in driver.find_elements(By.CSS_SELECTOR, "button.pagigation-btn-next")
                       if b.is_displayed() and b.is_enabled()]
            if not nxt:
                break
            driver.execute_script("arguments[0].click();", nxt[0])
            time.sleep(DELAY_SEC * 2)
    return rows


# ── 저장 ─────────────────────────────────────────────────────────────────────────

def save(rows: list[dict], out: Path) -> None:
    """faq_id 를 회사별 일련번호로 붙이고, (회사, 질문) 중복을 빼서 저장."""
    seen, final, counters = set(), [], {}
    for r in rows:
        key = (r["company"], r["question"])
        if key in seen or not r["question"]:
            continue
        seen.add(key)
        prefix = "HYUNDAI" if r["company"] == "현대자동차" else "KIA"
        counters[prefix] = counters.get(prefix, 0) + 1
        final.append({"faq_id": f"{prefix}-{counters[prefix]:03d}", **r})
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(final)
    print(f"저장: {out} ({len(final)}건, 중복 {len(rows) - len(final)}건 제외)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="현대자동차·기아 FAQ 수집기 (Selenium)")
    ap.add_argument("--site", choices=["all", "hyundai", "kia"], default="all")
    ap.add_argument("--keywords", nargs="*", default=HYUNDAI_KEYWORDS, help="현대 FAQ 검색어")
    ap.add_argument("--tabs", nargs="*", default=None, help='기아 탭 (하위 탭은 "탭>하위" 형식)')
    ap.add_argument("--max-pages", type=int, default=MAX_PAGES)
    ap.add_argument("--out", type=Path, default=paths.RAW_CRAWL_DIR / "maker_faq.csv")
    ap.add_argument("--show", action="store_true", help="브라우저 창을 띄움 (headless 끄기)")
    args = ap.parse_args(argv)

    kia_tabs = KIA_TABS if args.tabs is None else [
        (t.split(">")[0].strip(), t.split(">")[1].strip() if ">" in t else None) for t in args.tabs]

    targets = []
    if args.site in ("all", "hyundai"):
        targets.append(("hyundai", HYUNDAI_URL))
    if args.site in ("all", "kia"):
        targets.append(("kia", KIA_URL))

    rows: list[dict] = []
    driver = make_driver(args.show)
    try:
        for name, url in targets:
            print(f"[{name}] robots.txt 확인: {url}")
            if not robots_allows(url):
                print(f"[{name}] robots.txt 가 허용하지 않아 건너뜁니다")
                continue
            if name == "hyundai":
                rows += crawl_hyundai(driver, args.keywords, args.max_pages)
            else:
                rows += crawl_kia(driver, kia_tabs, args.max_pages)
    finally:
        driver.quit()

    if not rows:
        print("수집된 FAQ 가 없습니다.")
        return 1
    save(rows, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
