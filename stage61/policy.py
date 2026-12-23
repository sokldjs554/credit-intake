"""Contextual decisions for packets. Only boolean evidence leaves the reader."""

import re
from stage52.continuity import norm
from stage60.policy import fields as legacy, decide as route, is_scan, COPY
from stage59.policy import REFERENCE, NEXT

REQUEST = re.compile(r"본인(?:행정)?정보(?:제3자)?제공요구서")
CLAIM = re.compile(
    r"보험금청구서(?!류)|피보험자인적사항|보험금청구내용|피보험자.{0,9}수익자"
)
ATTACH = re.compile(
    r"보험금(?:의)?청구(?:를)?위한.{0,12}동의서|보험금청구.{0,10}필수동의서"
)
CREDIT = re.compile(
    r"(개인|기업|법인).{0,12}정보.{0,26}(조회|수집|제공|이용).{0,12}동의서"
)
NUMBER = re.compile(
    r"^[^가-힣0-9]{0,5}(?:별표|별지(?:서식)?|서식|양식|붙임|첨부)제?(\d+(?:-\d+)?)"
)
TITLE = re.compile(
    r"신청서|위임장|동의서|확약서|서약서|신청양식|제공요구서|자가진단|계획서|확인서|계약서|약정서|요청서|설문조사|보고서|사업현황"
)
TABLE = re.compile(r"번호.{0,7}제한사유.{0,5}해[당탕].{0,2}[여예]부")


def clean(text):
    return re.sub(r"[\x00-\x1f\x7f]", "", norm(text))


def needs_wide(native, short):
    if not is_scan(native):
        return False
    h = clean(short)[:100]
    # Widen truncated or ambiguous headers only. Never compare a band with itself.
    if len(re.findall("[가-힣]", h)) < 9:
        return True
    if NUMBER.search(h) and not TITLE.search(h):
        return True
    return bool(
        re.search("요구서|약정서|동의서|신청서|계약서", h[:48])
        and not (
            NUMBER.search(h)
            or REQUEST.search(h)
            or CREDIT.search(h)
            or ATTACH.search(h)
        )
    )


def observe(texts, wide):
    # Empty wide bands have no consensus evidence. Short-only decisions use their own route.
    pages = []
    claim_age = 99
    prior_consent = False
    previous_id = previous_header = None
    for i, (native, short) in enumerate(texts):
        scan = is_scan(native)
        h = clean(short if scan else native)[:170]
        alt = clean(wide.get(i, ""))[:170]
        views = [h, alt] if scan else [h]
        attach = any(ATTACH.search(t[:85]) for t in views)
        start = any(CLAIM.search(t[:90]) for t in views) and not attach
        marker = next((m[1] for t in views if (m := NUMBER.match(t))), None)
        if i:
            pages.append(
                dict(
                    scan=scan,
                    reread=i in wide,
                    blocked=any(
                        REFERENCE.search(t[:36]) or NEXT.match(t) or COPY.search(t[:30])
                        for t in views
                    ),
                    request=any(REQUEST.search(t[:55]) for t in views),
                    checklist=any(TABLE.search(t[:45]) for t in views),
                    attachment=attach and (claim_age <= 3 or prior_consent),
                    restart=bool(
                        prior_consent
                        and start
                        and any(re.search("보험금청구서(?!류)", t[:46]) for t in views)
                    ),
                    claim=start
                    and any(re.search("보험금청구서(?!류)", t[:32]) for t in views),
                    numbered=bool(
                        marker
                        and marker != previous_id
                        and any(TITLE.search(t[:65]) for t in views)
                    ),
                    credit=any(
                        CREDIT.search(t[:62])
                        and re.search("귀중|필수|선택|동의합니다", t[:110])
                        for t in views
                    ),
                    salutation=any(
                        re.match(r"^.{0,10}은행.{0,10}은행과의.{0,12}거래", t)
                        for t in views
                    ),
                    repeat=bool(h and previous_header == h[:32]),
                    opaque=all(len(re.findall("[가-힣]", t)) < 5 for t in views),
                )
            )
        if marker:
            previous_id = marker
        if start:
            claim_age = 0
            prior_consent = False
        elif attach:
            prior_consent = True
        elif marker or any(REQUEST.search(t[:55]) for t in views):
            prior_consent = False
            claim_age = 99
        else:
            claim_age += 1
            if claim_age > 7:
                prior_consent = False
        previous_header = h[:32]
    return dict(local=pages, legacy=legacy(texts, wide))


def decide(rec, features):
    out = []
    base = route(rec, features["legacy"])
    for b, r, f, x in zip(
        base, rec["after"], features["legacy"], features["local"], strict=True
    ):
        answer = b["split"]
        reason = b["reason"]
        protect = x["blocked"] or f["continued"]
        if x["attachment"]:
            reason = "attached_claim_consent"
            answer = 0
        elif x["restart"] and not answer and not f["continued"]:
            reason = "next_claim"
            answer = 1
        elif not answer and not protect:
            if x["request"]:
                reason = "request"
            elif x["checklist"] and (f["signed"] or f["complete"]):
                reason = "signed_table"
            elif x["numbered"]:
                reason = "numbered_title"
            elif x["scan"] and not x["repeat"]:
                if x["credit"]:
                    reason = "credit_heading"
                elif x["salutation"]:
                    reason = "addressee"
            if reason != b["reason"]:
                answer = 1
        changed = answer != b["split"]
        # Preserve earlier alerts at uncertain joins. Known section IDs are reviewed on conflict.
        watch = bool(
            x["opaque"]
            or x["checklist"]
            or x["request"]
            or x["claim"]
            or changed
            or (
                not answer
                and (r["review"] or f["signed"] or x["credit"] or x["numbered"])
            )
        )
        level = max(4 if watch else 0, b["level"])
        if (
            x["scan"]
            and not x["reread"]
            and b["level"] == 5
            and f["empty"]
            and not x["opaque"]
            and not b["split"]
        ):
            level = 4 if watch else 2
        out.append(dict(split=answer, review=level >= 3, level=level, reason=reason))
    return out
