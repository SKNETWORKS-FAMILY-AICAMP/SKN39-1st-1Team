"""TS 한국교통안전공단 FAQ 수집기 (requests + BeautifulSoup).

notebooks/01_TS교통안전공단_FAQ_크롤링_테스트.ipynb 에서 검증한 코드를 재사용 가능한 스크립트로 옮기고,
docs/기획/크롤링약관.png 의 '데이터 수집 전 체크리스트'를 코드로 지킵니다.

  ✔ robots.txt 확인        수집 전에 robots.txt 를 읽어 허용된 경로인지 확인 (거부되면 중단)
  ✔ 요청 간격·호출 제한    요청 사이 0.5초 대기, 실패 시 최대 3회 재시도(점점 길게 대기), 카테고리당 최대 100쪽
  ✔ 개인정보 미수집        공개 FAQ 게시판의 질문·답변만 수집 (연락처 마스킹은 faq/preprocess.py 에서)
  ✔ 출처·수집 시각 저장    행마다 source_url · collected_at 기록
  ✔ 실패한 요청 기록       재시도 후에도 실패한 요청은 *_errors.csv 로 따로 저장

사용법 (프로젝트 루트에서)
  python -m faq.crawl_kotsa                       # data/raw/faq/kotsa_faq.csv 로 저장
  python -m faq.crawl_kotsa --out 다른경로.csv     # 저장 위치 지정
  python -m faq.crawl_kotsa --categories C01 C05  # 일부 카테고리만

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
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import paths  # noqa: E402

SITE = "https://main.kotsa.or.kr"
BASE_URL = f"{SITE}/portal/bbs/faq_list.do"
MENU_CODE = "04010100"
USER_AGENT = "Mozilla/5.0 (compatible; SKN-SilverDrive-FAQ-Crawler/1.0; educational project)"
CATEGORIES = {"C01": "검사", "C05": "도로안전", "C09": "안전연구", "C10": "첨단검사"}
FIELDS = ["faq_id", "company", "category_code", "category", "page_number", "question", "answer", "source_url",
          "collected_at"]

DELAY_SEC = 0.5
MAX_RETRIES = 3
MAX_PAGES = 100
TIMEOUT = 15


def robots_allows(url: str, user_agent: str = USER_AGENT) -> bool:
    """robots.txt 가 해당 URL 수집을 허용하는지. robots.txt 를 못 읽으면 보수적으로 False."""
    rp = robotparser.RobotFileParser()
    rp.set_url(urljoin(SITE, "/robots.txt"))
    try:
        resp = requests.get(rp.url, headers={"User-Agent": user_agent}, timeout=TIMEOUT)
    except requests.RequestException as e:
        print(f"⚠ robots.txt 를 읽지 못했습니다: {e}")
        return False
    if resp.status_code == 404:  # robots.txt 가 없으면 제한 없음 (표준 해석)
        return True
    if resp.status_code >= 400:
        print(f"⚠ robots.txt 응답 {resp.status_code} — 안전하게 수집을 중단합니다.")
        return False
    if "html" in resp.headers.get("Content-Type", "").lower() or resp.text.lstrip()[:15].lower().startswith("<!doctype"):
        # 방화벽 차단·오류 페이지가 robots.txt 자리에 온 경우 — 규칙을 알 수 없으니 수집하지 않는다
        print("⚠ robots.txt 대신 HTML 페이지가 왔습니다 (방화벽 차단 등) — 안전하게 수집을 중단합니다.")
        return False
    rp.parse(resp.text.splitlines())
    return rp.can_fetch(user_agent, url)


class Crawler:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.errors: list[dict] = []

    def get(self, category: str, page: int) -> tuple[str, str] | None:
        """한 쪽을 받아 (html, 실제 URL). 재시도 후에도 실패하면 오류를 기록하고 None."""
        params = {"menuCode": MENU_CODE, "cateCode": category, "pageNumb": page}
        last_err = ""
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = self.session.get(BASE_URL, params=params, timeout=TIMEOUT)
                resp.raise_for_status()
                resp.encoding = resp.apparent_encoding
                return resp.text, resp.url
            except requests.RequestException as e:
                last_err = f"{type(e).__name__}: {e}"
                time.sleep(DELAY_SEC * 2 ** attempt)
        self.errors.append({"category_code": category, "page_number": page, "error": last_err[:300],
                            "failed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
        print(f"  ✖ {category} {page}쪽 실패 — {last_err[:120]}")
        return None


def last_page(html: str) -> int | None:
    m = re.search(r"페이지\s*(\d+)\s*/\s*(\d+)", BeautifulSoup(html, "html.parser").get_text(" ", strip=True))
    return int(m.group(2)) if m else None


def parse_faq(html: str, category: str, page: int, source_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for i, item in enumerate(soup.select('div[data-bbsList="faq"] > ul > li'), start=1):
        q_tag = item.select_one("a")
        if q_tag is None:
            continue
        for hidden in q_tag.select("span.hidden"):
            hidden.decompose()
        question = q_tag.get_text(" ", strip=True)
        a_tag = item.select_one('div[data-bbsBody="conts"] > pre')
        answer = a_tag.get_text("\n", strip=True) if a_tag else ""
        if not question:
            continue
        rows.append({"faq_id": f"TS-{category}-{page}-{i}", "company": "TS 한국교통안전공단",
                     "category_code": category, "category": CATEGORIES[category], "page_number": page,
                     "question": question, "answer": answer, "source_url": source_url,
                     "collected_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
    return rows


def crawl(categories: list[str]) -> tuple[list[dict], list[dict]]:
    c = Crawler()
    results, seen = [], set()
    for code in categories:
        print(f"[{code}] {CATEGORIES[code]}")
        page, total = 1, None
        while page <= MAX_PAGES:
            got = c.get(code, page)
            if got is None:
                break
            html, url = got
            if page == 1:
                total = last_page(html)
            rows = parse_faq(html, code, page, url)
            if not rows:
                print(f"  {page}쪽: 글 없음 → 종료")
                break
            new = [r for r in rows if (r["category_code"], r["question"], r["answer"]) not in seen]
            seen.update((r["category_code"], r["question"], r["answer"]) for r in new)
            results.extend(new)
            print(f"  {page}쪽: {len(new)}건")
            if total is not None and page >= total:
                break
            page += 1
            time.sleep(DELAY_SEC)
    return results, c.errors


def save_csv(rows: list[dict], path: Path, fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TS 한국교통안전공단 FAQ 수집 (BS4)")
    ap.add_argument("--out", type=Path, default=paths.RAW_CRAWL_DIR / "kotsa_faq.csv")
    ap.add_argument("--categories", nargs="+", choices=list(CATEGORIES), default=list(CATEGORIES))
    args = ap.parse_args(argv)

    out = args.out.resolve()
    protected = [paths.CLEAN_DIR.resolve(), paths.RAW_DIR.resolve()]
    if any(out.is_relative_to(p) for p in protected):
        print("✖ data/원본, data/정제완료 에는 쓸 수 없습니다 (읽기 전용). 다른 경로를 지정하세요.")
        return 2

    if not robots_allows(f"{BASE_URL}?menuCode={MENU_CODE}"):
        print("✖ robots.txt 가 이 경로의 수집을 허용하지 않아 중단합니다.")
        return 1
    print("✔ robots.txt 확인: 수집 허용")

    rows, errors = crawl(args.categories)
    save_csv(rows, out, FIELDS)
    print(f"\n✔ {len(rows)}건 저장 → {out}")
    for code in args.categories:
        print(f"   {code} {CATEGORIES[code]}: {sum(r['category_code'] == code for r in rows)}건")
    if errors:
        err_path = out.with_name(out.stem + "_errors.csv")
        save_csv(errors, err_path, ["category_code", "page_number", "error", "failed_at"])
        print(f"⚠ 실패한 요청 {len(errors)}건 → {err_path}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
