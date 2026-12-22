"""Ordered context, not packet size or document IDs. All decisions are proposals."""

from dataclasses import dataclass
import re, unicodedata, math

RECIPIENT = r"(?:고객|회원|채무자|계약자|신청인|본인)(?:교부|보관|수령|제공)?용"
OFFICE = r"(?:은행|금융기관|회사|지점|당사|영업점)(?:보관)?용"
ROLE = re.compile(RECIPIENT + "|" + OFFICE)
TITLE = re.compile(
    "신청서|신청및약정서|약정서|약관|유의사항|동의서|계약서|청구서|요청서|신고서|확인서|인수증|경위서"
)
FORM = re.compile(r"([A-Z]{2,5}-(?:[A-Z]-)?[0-9]{3,6}(?:-\d{4,8})?)")


@dataclass(frozen=True)
class Page:
    kind: str
    stem: str
    copy: bool
    office: bool
    code: str
    counter: tuple
    body: bool
    variant: bool


def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).upper())


def describe(native, ocr):
    n, o = norm(native), norm(ocr)
    header = n[:42]
    edge = n[-90:]
    codes = FORM.findall(edge) or FORM.findall(header)
    counter = ()
    for m in re.finditer(
        r"(?:페이지|PAGE|^|[^\d./])(\d{1,2})(?:/|OF)(\d{1,2})(?=$|[^\d./])",
        native.rstrip()[-50:].upper() + " " + n[-22:] + " " + n[:22],
    ):
        i, j = map(int, m.groups())
        if 1 <= i <= j <= 50 and j >= 2:
            counter = (i, j)
            break
    # Require a title near the beginning. Mentions deep inside prose are not labels.
    kind = stem = ""
    raw = header or o[:42]
    body = bool(re.match(r"^(?:제(?:[2-9]|\d{2})조|[②-⑳]|\([2-9]\)|[2-9]\.)", native.strip()))
    for s in (header, o[:42]):
        m = TITLE.search(s)
        if (
            not m
            or m.start() > 26
            or body
            or re.search(r"본인[은이]|동의합니다|수령|교부받", s[: m.start()])
        ):
            continue
        kind = m.group()
        if re.search("서류안내|이용방법안내|작성안내", s[:30]):
            kind = "유의사항"
        stem = re.sub("[^가-힣A-Z0-9]", "", ROLE.sub("", s[: m.start()]))
        raw = re.split("본인은|본인확인|수령|받았|확인합니다", s[: m.end() + 9])[0]
        break
    if not kind and re.search("서류안내|이용방법안내|작성안내", raw[:30]):
        kind = "유의사항"
    return Page(
        kind,
        stem,
        bool(re.search(RECIPIENT, raw)),
        bool(re.search(OFFICE, raw)),
        codes[-1] if codes else "",
        counter,
        body,
        bool(re.search("개인용|개인사업자용|법인용|인자용|별지", raw)),
    )


def related(a, b):
    if not a or not b:
        return False

    def grams(t):
        return {t[i : i + 2] for i in range(len(t) - 1)}

    return (
        a == b
        or (min(len(a), len(b)) >= 2 and (a.startswith(b) or b.startswith(a)))
        or len(grams(a) & grams(b)) >= 2
    )


def decide(history, p, score):
    prev = history[-1]
    root = history[0]
    same_code = p.code and p.code == prev.code
    if p.code and prev.code and not same_code:
        return True, "changed_code"
    if p.counter and prev.counter and p.counter == (prev.counter[0] + 1, prev.counter[1]):
        return False, "series"
    if p.copy and any(q.office and q.kind == p.kind and related(q.stem, p.stem) for q in history):
        return False, "matched_copy"
    if p.counter and p.counter[0] == 1:
        return True, "page_one"
    if same_code and (p.variant or not p.kind or p.kind != prev.kind or p.copy != prev.copy):
        return False, "shared_code"
    if (
        root.counter
        and root.counter[0] == 1
        and len(history) < root.counter[1]
        and not p.kind
        and not p.code
        and len(history) >= 2
        and history[1].counter == (2, root.counter[1])
    ):
        return False, "open_series"
    if p.kind == "확인서" and p.code and not same_code:
        return True, "coded_form"
    if p.kind == "약관":
        if prev.kind == "약관" and not re.search("부속|특별|추가", p.stem):
            return True, "next_terms"
        if (
            root.kind in ("신청서", "신청및약정서")
            and prev.kind != "약정서"
            and (related(root.stem, p.stem) or score < 0.8 or (len(history) > 1 and not prev.kind))
        ):
            return False, "attached_terms"
        return True, "terms_start"
    if p.kind == "유의사항" and (related(root.stem, p.stem) or root.kind.endswith("신청서")):
        return False, "guidance"
    if p.kind in ("신청서", "신청및약정서", "청구서", "신고서", "요청서", "계약서"):
        if (
            p.kind == root.kind
            and p.stem == root.stem
            and p.variant
            and (p.variant != root.variant or len(history) > 1)
        ):
            return False, "title_variant"
        if (
            p.kind == root.kind
            and root.stem == p.stem
            and root.office
            and len(history) > 1
            and not p.office
        ):
            return False, "office_repeat"
        return True, "new_application"
    if p.kind == "약정서":
        if p.office and root.kind == "신청서" and related(root.stem, p.stem):
            return False, "office_part"
        if not p.variant and root.kind == "신청서" and related(root.stem, p.stem) and score < 0.85:
            return False, "linked_agreement"
        return True, "agreement_start"
    if p.body or p.kind in ("경위서", "인수증"):
        return False, "body"
    return score >= 0.5, "visual"


def segment(pages, scores):
    if (
        not pages
        or len(pages) != len(scores) + 1
        or not all(math.isfinite(s) and 0 <= s <= 1 for s in scores)
    ):
        raise ValueError("inconsistent sequence")
    history = pages[:1]
    rows = []
    for page, score in zip(pages[1:], scores):
        split, reason = decide(history, page, score)
        flag = (
            split != (score >= 0.5)
            or 0.35 <= score <= 0.65
            or page.copy
            or page.kind in ("약관", "약정서")
            or reason in ("office_repeat", "open_series", "title_variant")
        )
        rows.append(dict(split=int(split), reason=reason, review=flag))
        if split:
            history = []
        history.append(page)
    return rows
