"""Distinguish re-start evidence from agreement between low layout scores."""

import re
from stage52.continuity import norm

# Only a heading or a legal caption immediately followed by a form identifier.
# Do not treat a numbered form mentioned in the body as a page header.
CODE = re.compile(
    r"^[^가-힣A-Z0-9]{0,6}(?:[가-힣·ㆍ()「」]{1,56}(?:규칙|법령|법|시행령|지침|고시|규정|조례|요령|기준)[\[<【〔])?"
    r"(?P<marker>(?:(?:별지|서식|양식|붙임|별첨)(?:서식)?제?\d+(?:[-의]\d+)?(?:호)?(?:서식)?|제\d+호서식))"
    r"(?P<end>[\]】〕>.)]|(?=[가-힣]))"
)
TITLE = re.compile(
    "신청서|신고서|동의서|계획서|청구서|위임장|약정서|확약서|확인서|통지서|계약서|서약서|보고서|진술서|청약서|요청서"
)
NEXT = re.compile(r"^(?:[\[(【]?(?:뒤쪽|뒷면|후면)|\(?제?[2-9]\d?쪽|\(?[2-9]\d?/\d+쪽)")
CONSENT = re.compile(r"^(?:\[(?:필수|선택)\])?[^.]{1,52}?동의서")
REFERENCE = re.compile(
    "참조|참고|작성방법|작성요령|작성예시|제출서류목록|구비서류목록|첨부서류목록|서식목록"
)


def extract(texts):
    """Return only booleans. Keep caption strings in memory for sibling comparisons."""
    last_id = None
    out = []
    for i, (text, ocr) in enumerate(texts):
        s = norm(text)
        h = s[:160]
        code = CODE.match(h)
        marker = code["marker"] if code else None
        body = h[code.end() :] if code else h
        back = bool(NEXT.match(body))
        title = TITLE.search(body[:86])
        consent = CONSENT.match(h)
        scan = norm(ocr)[:110] if not h else ""
        if i:
            distinct = bool(consent and previous and consent[0] != previous[0])
            out.append(
                dict(
                    marker=bool(marker),
                    changed=bool(marker and marker != last_id),
                    labelled=bool(title),
                    continued=back,
                    citation=bool(
                        REFERENCE.search(body[:65])
                        or re.match(
                            "(?:에따라|에의한|를제출|을제출|과같이|에기재)", body
                        )
                    ),
                    changed_consent=distinct,
                    recipient=bool(consent and "귀중" in h[:92]),
                    complete=finished,
                    signed_before=signed,
                    scan_heading=bool(
                        scan
                        and TITLE.search(scan)
                        and re.search(r"(서식|별지|붙임|양식|첨부)", scan)
                    ),
                    new_title=bool(
                        title
                        and title.start() < 36
                        and body[: title.end()] != previous_title
                    ),
                )
            )
        previous_title = body[: title.end()] if title else None
        signed = bool(re.search(r"귀하|귀중|서명|직인|\(인\)", s[-80:]))
        previous = consent
        finished = any(
            x == y and int(x) > 1
            for x, y in re.findall(r"\((\d{1,2})-(\d{1,2})\)", s[-110:])
        )
        if marker and not back:
            last_id = marker
    return out


def decide(rec, observations):
    out = []
    for old, obs, signals, ev, tag in zip(
        rec["after"],
        observations,
        rec["signals"],
        rec["evidence"],
        rec["tags"],
        strict=True,
    ):
        split = old["split"]
        review = old["review"]
        why = "unchanged"
        protected = (
            obs["continued"]
            or signals["back"]
            or signals["sequence"]
            or signals["copy"]
            or ev["appendix"]
            or tag == "notice"
        )
        if not split and not protected and not obs["citation"]:
            if obs["changed"] and obs["labelled"] and ev["text"]:
                split, review, why = 1, True, "new_identifier"
            elif (
                obs["changed_consent"]
                and obs["recipient"]
                and obs["complete"]
                and ev["text"]
            ):
                split, review, why = 1, True, "finished_then_new_consent"
            elif (
                obs["marker"]
                or obs["changed_consent"]
                or signals["form"]
                or obs["scan_heading"]
                or (obs["new_title"] and obs["signed_before"])
            ):
                review, why = True, "weak_heading"
        out.append(dict(split=split, review=review, reason=why))
    return out
