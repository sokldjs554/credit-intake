"""Evidence-gated alternative. Keep the earlier model when headers alone are ambiguous."""

from dataclasses import replace
import re
from .continuity import describe, norm, related, decide

MAIN = {
    "신청서",
    "청구서",
    "요청서",
    "의뢰서",
    "신고서",
    "계약서",
    "신청및약정서",
    "문진표",
    "요구서",
}
EXTRA = re.compile("의뢰서|요구서|문진표|특약|위임장|동의서|승낙서|수령증")


def header(native, ocr):
    text = norm(native)
    # Read visual header if the native text contains no title or is in reading order after the body.
    head = describe(native, ocr)
    s = text[:42] if len(re.findall("[가-힣]", text[:42])) >= 4 else norm(ocr)[:42]
    alt = EXTRA.search(s)
    if alt and alt.start() <= 25 and not head.body and not head.kind:
        head = replace(head, kind=alt.group(), stem=s[: alt.start()])
    if re.match("^[※*▣■]?(안내사항|유의사항|별첨|추가작성|작성요령|첨부서류|제출서류|참고)", s):
        head = replace(head, body=True)
    if re.search(r"^(?:제\d+조|\d{1,2}[.、]|[가-하][.]|※|[①-⑳])", native.lstrip()[:8]):
        head = replace(head, body=True)
    return head


def transition(stack, p, score, aux, similarity):
    root = stack[0]
    last = stack[-1]
    v = score >= 0.5
    related_root = related(root.stem, p.stem)
    split, reason = decide(stack, p, aux)
    if reason in (
        "changed_code",
        "series",
        "matched_copy",
        "open_series",
        "coded_form",
        "office_repeat",
    ):
        return split, reason
    # Recurring page layouts count only with another cue (e.g. alternating form/rider).
    if (
        len(stack) >= 2
        and similarity > 0.94
        and (last.kind in ("약관", "특약") or p.copy or p.kind in ("약관", "특약"))
    ):
        return False, "repeated_set"
    if p.body:
        return False, "body"
    if p.kind in ("약관", "특약"):
        if (
            last.kind == p.kind
            and related(last.stem, p.stem)
            and not re.search("부속|추가", p.stem)
        ):
            return True, "terms_restart"
        if last.kind == "약정서" or (root.kind in ("약관", "약정서", "특약") and score > 0.25):
            return True, "separate_terms"
        if root.kind in MAIN and (related_root or score < 0.65 or last.kind == "약관"):
            return False, "attachment"
        return v, "weak_terms"
    if reason in ("shared_code", "title_variant", "office_part", "linked_agreement", "guidance"):
        return False, reason
    if p.kind == "약정서":
        if p.office or (root.kind in MAIN and not p.variant and related_root and not v):
            return False, "paired_contract"
        return True, "new_contract"
    if p.kind in MAIN:
        if root.kind == p.kind and root.stem == p.stem and (p.variant or score < 0.4):
            return False, "repeated_title"
        if root.kind in MAIN and p.kind == root.kind and related_root and not v:
            return False, "related_title"
        if p.kind != root.kind or p.stem != root.stem:
            if (
                score >= 0.2
                or aux >= 0.25
                or last.kind in ("약정서", "약관", "동의서", "특약")
                or (root.kind in MAIN and not related_root and p.stem and root.stem)
            ):
                return True, "distinct_title"
    if p.kind in ("경위서", "인수증", "승낙서") or (p.kind == "위임장" and root.kind in MAIN):
        return False, "supporting_page"
    if p.kind == "동의서" and root.kind in MAIN and score < 0.9:
        return False, "consent"
    return v, "visual107"


def guard(text, scores, sim):
    pages = [header(*t) for t in text]
    base, aux = scores["pair107"], scores["pair143"]
    if not pages or len(base) != len(aux) or len(pages) != len(base) + 1:
        raise ValueError("length")
    start = 0
    result = []
    for i, p in enumerate(pages[1:], 1):
        score = base[i - 1]
        similarity = max(sim[i, start:i], default=0)
        split, reason = transition(pages[start:i], p, score, aux[i - 1], similarity)
        review = bool(
            split != (score >= 0.5)
            or split != (aux[i - 1] >= 0.5)
            or p.copy
            or p.kind in ("약관", "약정서", "특약")
            or 0.35 <= score <= 0.65
            or reason in ("repeated_set", "repeated_title", "related_title", "consent")
        )
        result.append(dict(split=int(split), reason=reason, review=review))
        if split:
            start = i
    return result
