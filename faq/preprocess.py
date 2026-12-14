"""통합 FAQ: data/원본/FAQ 10개 파일(252건) → 마스킹 · 중복 제거 · 5단계(S1~S5) 분류 · 핵심/노이즈 판별.

- 연락처(02-xxx-xxxx, 1588-xxxx, 010-xxxx-xxxx …)와 이메일은 [연락처 마스킹] / [이메일 마스킹]으로 치환
- 같은 기관에서 질문·답변이 사실상 같은 글이 여러 번 수집된 경우 1건만 유지
- 고령운전과 무관한 행정·시스템·사업자용 문의(프린터 오류, 택시 양수교육 등)는 is_core=0으로 표시
  → 화면에서는 기본으로 숨기고, 토글로 전체를 볼 수 있습니다.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from common import paths

SELENIUM_COMPANIES = {"현대자동차", "기아"}

# ── 마스킹 ──────────────────────────────────────────────────────────────────
PHONE_RE = re.compile(
    r"(?<!\d)(?:\(0\d{1,2}\)\s?|0\d{1,2}[\s.\-])\d{3,4}[\s.\-]\d{4}(?!\d)"   # 02-123-4567, 031-8053-9800, 010-1234-5678, 080-600-6000
    r"|(?<!\d)1[568]\d{2}[\s.\-]\d{4}(?:/\d{4})?(?!\d)"                       # 1577-0990, 1566-4782/4682, 1899-9988 (19xx 연도 범위는 제외)
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_MASK = "[연락처 마스킹]"
EMAIL_MASK = "[이메일 마스킹]"


def mask_text(text: str) -> str:
    text = EMAIL_RE.sub(EMAIL_MASK, text)
    return PHONE_RE.sub(PHONE_MASK, text)


# ── 5단계 분류 규칙 (위에서부터 먼저 맞는 단계) ──────────────────────────────
STAGE_RULES: list[tuple[str, re.Pattern]] = [
    ("S5", re.compile(r"자진\s*반납|폐차|말소|이전\s*등록|명의\s*이전|이전등록|소유자\s*사망|중고차|매매|운행\s*정지")),
    ("S2", re.compile(r"택시|양수|운수|화물\s*운송|통학버스|어린이보호차량|카시트|공익제보|TAGO|대중교통")),
    ("S1", re.compile(r"적성\s*검사|면허\s*갱신|갱신\s*(주기|기간)|치매|인지\s*선별|고령\s*운전자|면허증\s*사진|운전면허증|교통안전교육|운전면허")),
    ("S2", re.compile(r"긴급|출동|견인|SOS|에어백|경고등|시동이\s*꺼|노킹|미끄|체인|도난|연료\s*부족|HOLD|핸들\s*락|잠김|충돌")),
    ("S3", re.compile(r"내비|빌트인\s*캠|블랙박스|헤드업|클러스터|카메라|블루링크|주행\s*보조|ADAS|차로|크루즈")),
    ("S4", re.compile(r"검사|정비|타이어|배터리|파킹\s*브레이크|EPB|스마트\s*키|디지털\s*키|Digital\s*Key|서비스\s*센터|리콜|결함|소음|연비|에어컨|냉매|재생|엔진|변속|과태료|진단")),
]
COMPANY_DEFAULT_STAGE = {
    "도로교통공단": "S1", "TS 한국교통안전공단": "S4", "자동차365": "S5", "현대자동차": "S4", "기아": "S4",
}

# ── 핵심/노이즈 판별 (질문·태그·분류명 기준) ─────────────────────────────────
NOISE_RE = re.compile(
    r"법인|이륜|택시|양수|화물\s*운송|운수종사자|운수회사|운송사업|제작자|자기인증|기술\s*검토|제원|최초\s*안전검사|"
    r"안전검사\s*신청|병행수입|국내조립|프린터|출력|인증서|TouchEn|키보드\s*보안|원격지원|모래시계|직인|정보연계|"
    r"문서확인번호|TTS|보험금|손해배상|진료비|청구서류|지불보증|에어컨|냉매|연비|저작물|홈페이지|해지|PBV|통합\s*계정|"
    r"사용설명|상용|시승|LUG-DOWN|질소산화물|통학버스|어린이보호차량|카시트|TAGO|공익제보|트레일러|통관|외국인|"
    r"사용본거지|민원|등록원부|열람|소유자\s*정보|소유자명|현물출자|파산|딜러|판매상|매매업자|여객자동차|계기판이\s*교체|"
    r"번호판의\s*이동|사전안내엽서|알림톡|계좌번호|재타각|안개등|FTA|방향지시등|미수검|월마감|재직|퇴직|실적신고|매연저감|"
    r"신형번호판|세자리수|완납|압류|체납|범칙금|장애|신차구입|주행거리계|지정정비사업자|짐을\s*실은|자격요건|관리주체|"
    r"번호판을\s*어떻게|번호판\s*추가|LIGHT|라이트\s*서비스|오류가\s*발생|보상\s*받을"
)
NOISE_CATEGORIES = {"이용안내", "기타", "법인차량", "이륜차", "등록원부발급", "민원찾아요", "알리미서비스", "등록증발급", "안전연구"}
KEEP_RE = re.compile(r"리콜|결함\s*을\s*신고|자동차\s*관련\s*안전기준|폐차|말소|소유자\s*사망|자동차\s*등록증\s*재발급|정비\s*이력")

# 고령 운전자·보호자에게 특히 유용한 키워드 (추천 정렬 가중치)
SENIOR_RE = re.compile(r"고령|75세|70세|65세|치매|인지|자진\s*반납|적성\s*검사|갱신|교통안전교육|긴급|출동|견인|SOS|"
                       r"경고등|에어백|정기\s*검사|종합\s*검사|유효기간|타이어|폐차|말소|사망|빌트인|블랙박스|내비")

_TAG_RE = re.compile(r"^\s*\[([^\]]+)\]\s*")
_NORM_RE = re.compile(r"[\s\"'“”‘’´`\[\]\(\)（）,，.·…!?~\-]")


def _split_tags(question: str) -> tuple[str, list[str]]:
    tags = []
    q = question
    while True:
        m = _TAG_RE.match(q)
        if not m:
            break
        tags.append(m.group(1).strip())
        q = q[m.end():]
    return q.strip(), tags


def _norm(text: str) -> str:
    return _NORM_RE.sub("", str(text)).lower()


def _classify(question: str, tags: list[str], category: str, answer: str, company: str) -> str:
    head = " ".join([question, " ".join(tags)])
    for text in (head, category, answer[:240]):
        for stage, pat in STAGE_RULES:
            if pat.search(text):
                return stage
    return COMPANY_DEFAULT_STAGE.get(company, "S4")


def _is_core(question: str, tags: list[str], category: str) -> bool:
    head = " ".join([question, " ".join(tags)])
    if NOISE_RE.search(head):
        return False
    if category in NOISE_CATEGORIES and not KEEP_RE.search(head):
        return False
    return True


def _priority(question: str, answer: str, company: str, stage: str, is_core: bool) -> int:
    score = 3 * len(set(SENIOR_RE.findall(question))) + min(len(set(SENIOR_RE.findall(answer))), 3)
    if stage in {"S1", "S5"} and company == "도로교통공단":
        score += 4
    if stage == "S4" and company in {"TS 한국교통안전공단", "자동차365"}:
        score += 1
    if stage in {"S2", "S3"} and company in SELENIUM_COMPANIES:
        score += 1
    if not is_core:
        score -= 10
    return score


def load_raw_faq(faq_dir: Path | None = None) -> pd.DataFrame:
    """원본 10개 CSV를 하나로 합친다(가공 전, 252행)."""
    faq_dir = faq_dir or paths.FAQ_DIR
    frames = []
    for f in sorted(faq_dir.glob("*.csv")):
        df = pd.read_csv(f, encoding="utf-8-sig", dtype=str).fillna("")
        df["source_file"] = f.name
        frames.append(df)
    if not frames:
        raise FileNotFoundError(f"FAQ CSV를 찾을 수 없습니다: {faq_dir}")
    return pd.concat(frames, ignore_index=True)


_AUTO_QUESTION_RE = re.compile(r"에\s*대한\s*안내는\s*무엇인가요\??$")


def _refined_questions() -> dict[str, str]:
    """1차 정제본(135건)에서 다듬어 둔 질문 문장을 재사용 (예: '이용안내에 대한 안내는…' → 자연스러운 질문).

    주의: 원본 현대·기아 파일 2개는 서로 같은 ID(HYUNDAI-001, KIA-001 …)를 쓰므로 ID만으로 덮어쓰면
    다른 글의 질문이 들어간다. 그래서 크롤러가 자동 생성한 어색한 질문에만 적용한다(_AUTO_QUESTION_RE).
    """
    try:
        f = pd.read_csv(paths.F_FAQ135, encoding="utf-8-sig", dtype=str).fillna("")
    except (OSError, ValueError):
        return {}
    return dict(zip(f["orig_faq_id"], f["question"]))


def build_faq_items(faq_dir: Path | None = None) -> tuple[pd.DataFrame, dict]:
    raw = load_raw_faq(faq_dir)
    refined = _refined_questions()
    rows = []
    for r in raw.itertuples(index=False):
        company = r.company.strip()
        q_raw = r.question.strip()
        if _AUTO_QUESTION_RE.search(q_raw) and r.faq_id in refined:
            q_raw = refined[r.faq_id].strip()
        question, tags = _split_tags(q_raw)
        category = r.category.strip()
        answer = re.sub(r"[ \t]+", " ", str(r.answer).replace("\xa0", " ").replace("\r\n", "\n")).strip()
        stage = _classify(question, tags, category, answer, company)
        core = _is_core(question, tags, category)
        rows.append({
            "orig_faq_id": r.faq_id,
            "company": company,
            "crawl_type": "Selenium" if company in SELENIUM_COMPANIES else "BS4",
            "stage_code": stage,
            "category": category,
            "tags": " · ".join(tags),
            "question": mask_text(question),
            "answer_masked": mask_text(answer),
            "source_url": r.source_url.strip(),
            "collected_at": r.collected_at.strip(),
            "is_core": int(core),
            "priority_score": _priority(question, answer, company, stage, core),
            "_qn": _norm(question), "_an": _norm(answer),
            "source_file": r.source_file,
        })
    df = pd.DataFrame(rows)
    n_raw = len(df)
    dup_mask = df.duplicated(subset=["company", "_qn", "_an"], keep="first")
    dups = df[dup_mask][["company", "question"]].to_dict("records")
    df = df[~dup_mask].reset_index(drop=True)
    masked_phone = int(raw["answer"].astype(str).str.count(PHONE_RE).sum() + raw["question"].astype(str).str.count(PHONE_RE).sum())
    masked_email = int(raw["answer"].astype(str).str.count(EMAIL_RE).sum())
    df.insert(0, "faq_id", [f"FAQ-{i:03d}" for i in range(1, len(df) + 1)])
    df = df.drop(columns=["_qn", "_an"])
    ts = pd.to_datetime(df["collected_at"], errors="coerce")
    df["collected_at"] = ts.dt.strftime("%Y-%m-%d %H:%M:%S").where(ts.notna(), None)
    audit = {
        "raw_rows": n_raw,
        "files": int(raw["source_file"].nunique()),
        "duplicates_removed": len(dups),
        "duplicate_examples": dups[:20],
        "rows": len(df),
        "core_rows": int(df["is_core"].sum()),
        "masked_phone": masked_phone,
        "masked_email": masked_email,
        "remaining_phone_patterns": int(df["answer_masked"].str.count(PHONE_RE).sum()),
    }
    return df, audit
