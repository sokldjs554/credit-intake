"""Refine adjacent page decisions. Inputs never include source names or packet labels."""

from dataclasses import dataclass
import re
from stage52.continuity import norm

TITLE = re.compile(r"신청서|신고서|확인서|계약서|약정서|청구서|요청서|위임장|의뢰서|동의서|약관")
COUNTER = re.compile(r"(?<![\d./])(\d{1,2})\s*(?:/|OF)\s*(\d{1,2})(?![\d./])", re.I)


@dataclass(frozen=True)
class Signals:
    head: str
    counter: tuple
    serial: int
    imprint: str
    law: str
    weak: bool
    first_article: bool


def signals(native, ocr, footer=""):
    # Match printed counters apart from dates. Use the original text for trailing digits.
    weak = len(re.findall("[가-힣]", native)) < 5
    t = (ocr if weak else native).strip()
    head = norm(t)[:115]
    edge = t[-150:] if not weak else footer[-150:]
    matches = [
        (int(a), int(b))
        for a, b in COUNTER.findall(edge)
        if 1 <= int(a) <= int(b) <= 20 and int(b) > 1
    ]
    counter = matches[-1] if matches else ()
    rev = re.search(r"[(](\d{1,2})-(\d{1,2})[)]", norm(edge))
    if rev and 1 <= int(rev[2]) <= int(rev[1]) <= 20 and int(rev[1]) > 1:
        counter = (int(rev[2]), int(rev[1]))
    folio = re.search(r"(?:^|\s{3,}|\n)-?\s*(\d{1,2})\s*-?$", edge)
    serial = int(folio[1]) if folio else 0
    imprint = norm(t[: -len(folio[1])])[-24:] if folio else ""
    law = re.match(r"^[「『<\[]?(.{1,26}?약관)", head)
    return Signals(
        head,
        counter,
        serial,
        imprint,
        law[1] if law else "",
        weak,
        bool(re.search(r"제0?1조", head[:65])),
    )


def decide(a, b, row):
    h = b.head
    title = TITLE.search(h[:42])
    # Keep protected matches, including the first page of a multi-page client set.
    if row["reason"] in {"client_counterpart", "matched_copy", "client_terms", "ordered_pages"}:
        return None
    if a.counter and b.counter and b.counter == (a.counter[0] + 1, a.counter[1]):
        return 0, "folio_sequence"
    if a.serial and b.serial == a.serial + 1 and len(a.imprint) >= 16 and a.imprint == b.imprint:
        return 0, "same_footer_sequence"
    if (
        b.counter
        and b.counter[0] == 1
        and title
        and not (a.counter and b.counter == a.counter)
        and not re.search("고객용|보관용|은행용|별지|개인.신용.정보|첨부", h[:40])
    ):
        return 1, "first_folio_title"
    if b.law and b.law == a.law and not b.first_article:
        return 0, "running_terms"
    if row["reason"] == "terms_restart" and re.match(
        r"^(?:니다[.]|한다[.]|[①-⑳]|[가-힣]{1,4}로서)", h
    ):
        return 0, "running_sentence"
    if (
        b.law
        and b.first_article
        and (not a.law or a.law[:3] != b.law[:3])
        and (
            "법인고객용" in h[:46] or "개인고객용" in h[:46] or row["reason"] == "product_appendix"
        )
        and b.law != a.law
    ):
        return 1, "new_terms_heading"
    if re.match("^※?은행은본인에게이.{0,14}약정서", h):
        return 1, "contract_opening"
    if re.match(r"^(?:이계약의체결을증명|<별지\d|\[별지\d)", h):
        return 0, "annex_or_closing"
    if (
        not row["split"]
        and row["reason"] in ("body", "visual107")
        and title
        and title[0] in ("신청서", "약정서", "청구서", "신고서", "위임장")
        and not re.search(
            "제[0-9]+조|별지|첨부|은행용|보관용|고객용|서류|[.]|본인은|신청서의|신청서를",
            h[: title.end() + 1],
        )
        and not TITLE.search(a.head[:42])
    ):
        return 1, "unrelated_opening"
    if (
        re.search(r"개인.{0,4}정보", h[:30])
        and re.search("수집|조회|고객권리", h[:48])
        and not b.first_article
        and row["reason"] in {"visual107", "distinct_title", "form_start"}
    ):
        return 0, "data_consent_attachment"
    return None


def refine(text, base):
    if not text or len(base) + 1 != len(text):
        raise ValueError("inconsistent packet")
    pages = [signals(*p) for p in text]
    result = []
    start = 0
    for a, b, row in zip(pages[:-1], pages[1:], base, strict=True):
        choice = decide(a, b, row)
        if choice == (1, "first_folio_title"):
            title = TITLE.search(b.head[:42])
            key = b.head[: title.end()]
            if len(key) >= 7 and any(key in p.head[:60] for p in pages[start : len(result) + 1]):
                choice = None
        # A matching office copy can be separated from the client counterpart by an annex.
        if "고객보관용" in b.head[:45] or "고객용" in b.head[:45]:
            stem = re.search(r"([가-힣A-Z0-9]{3,16}(?:신청서|약정서|계약서))", b.head[:42])
            if stem and any(
                stem[1][-8:] in p.head[:55]
                and "고객용" not in p.head
                and "고객보관용" not in p.head
                for p in pages[max(start, len(result) - 2) : len(result) + 1]
            ):
                choice = 0, "linked_counterpart"
        change = choice is not None and choice[0] != row["split"]
        # Surface conflicts even if a proposed merge is retained. No implicit clearance.
        flags = []
        if change:
            flags.append("override")
        if not row["split"] and (b.counter and b.counter[0] == 1 or b.serial == 1):
            flags.append("number_restart")
        if (
            not row["split"]
            and row["reason"] in ("visual107", "body")
            and TITLE.search(b.head[:40])
        ):
            flags.append("possible_title")
        if b.weak and (len(b.head) < 8 or TITLE.search(b.head[:40])):
            flags.append("ocr_header")
        if not b.head or not a.head:
            flags.append("missing_text")
        result.append(
            dict(
                split=choice[0] if change else row["split"],
                reason=choice[1] if change else row["reason"],
                review=bool(row["review"] or flags),
                flags=flags,
            )
        )
        if result[-1]["split"]:
            start = len(result)
    return result
