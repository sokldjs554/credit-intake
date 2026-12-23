"""No issuer, position, or ground truth inputs. Risk levels are ordinal."""

import re
from stage52.continuity import norm
from stage59.policy import CODE, TITLE, NEXT, REFERENCE

ROLE = re.compile(
    TITLE.pattern
    + "|상품설명서|거래기본약관|기본약관|이용약관|설문조사|추천서|의뢰서|제안서|승낙서|승인서|약속|사전체크|신청절차안내|사용내역서|평가표"
)
COPY = re.compile("고객(보관)?용|본인용|교부용|신청인용|가입자용")
END = re.compile(r"귀하|서명|직인|날인|\(인\)")
INDEX = re.compile("(?:제?([0-9]{1,2})호서식|(?:별지|서식|붙임|양식)제?([0-9]{1,2}))")


def is_scan(text):
    return sum("가" <= c <= "힣" for c in norm(text)[:120]) < 5


def fields(texts, wide):
    """Emit categorical reasons only. Never persist raw headings or identifiers."""
    out = []
    last_role = last_title = last_code = None
    for i, (native, short) in enumerate(texts):
        scan = is_scan(native)
        a = norm(short)[:110]
        h = norm(wide.get(i, "") if scan else native)[:145]
        code = INDEX.search(h[:20])
        prev = INDEX.search(a[:20])
        token = code[0] if code else None
        role = ROLE.search(h[:72])
        title = h[: role.end()] if role else ""
        brand = role[0] if role else ""
        copy = bool(COPY.search(h[:42]))
        heading = bool(role and role.start() <= 34 and not REFERENCE.search(h[:42]))
        consent = bool(heading and brand == "동의서" and "귀중" in h[:95])
        same = (
            bool(title and (title == last_title or title == left_title)) if i else False
        )
        if i:
            out.append(
                dict(
                    scan=scan,
                    empty=not h,
                    copy=copy,
                    continued=bool(NEXT.match(h) or re.match(r"^\[?PAGE[2-9]\d?/", h)),
                    matched=bool(
                        token and prev and token == prev[0] and token != last_code
                    ),
                    recognized=bool(role and role.start() < 52),
                    both_views=bool(heading and brand in a[:50]),
                    same=same,
                    heading=heading,
                    changed=bool(heading and brand != last_role),
                    consent=consent,
                    addressee=bool(
                        "귀중" in h[:28] and re.search("거래|신용|정보", h[:110])
                    ),
                    lending_terms=bool(
                        "기본약관" in h[:24] and h[:66].count("약관") >= 2
                    ),
                    office=bool(
                        re.search(
                            "은행용|조합용|금융기관용|회사보관용|영업점용", h[:26]
                        )
                    ),
                    complete=finished,
                    start_article=bool(re.match("^제1조", h)),
                    signed=signed,
                    questionnaire=bool(heading and brand == "설문조사"),
                    alt_index=bool(
                        re.match(
                            r"^[^가-힣0-9]{0,4}(?:첨부|별지|서식|양식|붙임)제?\d", h
                        )
                    ),
                )
            )
        if token:
            last_code = token
        if heading and not copy:
            last_role, last_title = brand, title
        left_title = title
        tail = norm(native)[-86:]
        signed = bool(END.search(tail))
        finished = bool(
            re.search(r"(?:서명|\(인\)|날인)", tail) or re.search(r"\((\d+)-\1\)", tail)
        )
    return out


def proposal(b, s, f, o, tag):
    if b["split"]:
        return "prior"
    if (
        f["copy"]
        or f["continued"]
        or s["back"]
        or s["sequence"]
        or f["same"]
        or tag == "notice"
        or o["citation"]
    ):
        return "protected"
    if f["scan"]:
        if f["matched"] and f["recognized"]:
            return "scan_number"
        if (
            f["both_views"]
            and f["changed"]
            and (f["questionnaire"] or f["consent"] or f["office"])
        ):
            return "scan_agreement"
        return "unchanged"
    if f["consent"] or (f["addressee"] and f["complete"]):
        return "new_consent"
    if f["lending_terms"]:
        return "basic_terms"
    if f["office"] and f["heading"] and f["changed"]:
        return "office_form"
    if f["alt_index"] and f["recognized"]:
        return "other_form"
    if f["signed"] and f["changed"] and f["heading"] and not s["terms"]:
        return "signed_end"
    return "unchanged"


def risk(b, f, o, reason, p, q):
    # Review the most consequential contradictions and weak evidence first.
    if f["empty"]:
        return 5
    if reason in ("scan_number", "scan_agreement"):
        return 3
    if reason in (
        "new_consent",
        "basic_terms",
        "office_form",
        "other_form",
        "signed_end",
    ):
        return 4
    if b["split"]:
        if f["copy"] or f["same"] or f["continued"]:
            return 5
        if o["changed"] and o["labelled"] and not o["citation"]:
            return 1
        return 3
    if reason == "protected" and (f["copy"] or f["same"] or f["continued"]):
        return 1
    if f["scan"]:
        return 4 if f["recognized"] or f["matched"] or b["review"] else 2
    if b["reason"] == "weak_heading" and o["signed_before"] and o["new_title"]:
        return 4
    if (
        f["addressee"]
        or f["start_article"]
        or f["alt_index"]
        or (f["heading"] and f["changed"])
    ):
        return 4
    if max(p, q) > 0.65 or abs(p - q) > 0.4:
        return 3
    return 2 if b["review"] else 0


def decide(rec, features):
    result = []
    base = rec["base"]
    for b, s, f, o, tag, p, q in zip(
        rec["after"],
        base["signals"],
        features,
        rec["obs"],
        base["tags"],
        base["scores"],
        base["expanded"],
        strict=True,
    ):
        reason = proposal(b, s, f, o, tag)
        level = risk(b, f, o, reason, p, q)
        result.append(
            dict(
                split=int(reason not in ("unchanged", "protected")),
                review=level >= 3,
                level=level,
                reason=reason,
            )
        )
    return result
