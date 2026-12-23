"""Boundary policy with an auditable reason. No institution or file identifiers."""

import math, re
from stage52.continuity import norm
from stage57.veto import revise


def signals(left, right):
    a, b = norm(left), norm(right)
    h = b[:110]
    back = bool(
        re.search(
            r"^[^가-힣]{0,4}(?:뒷면|뒤쪽|후면)|^[【\[].{1,13}[】\]].{0,3}(?:뒷면|뒤쪽)",
            h,
        )
    )
    continued = bool(re.match(r"^\(?제?[2-9]\d?쪽\)?", h))
    numbered = bool(re.search(r"(?:별지|서식|첨부|붙임|별표).{0,7}[0-9]", h[:48]))
    title = bool(
        re.search(
            r"신청서|청약서|신고서|동의서|사업계획서|청구서|위임장|약정서|확약서|확인서|통지서|계약서",
            h[:74],
        )
    )

    def count(s):
        for t, p in re.findall(r"\((\d{1,2})-(\d{1,2})\)", s[-105:]):
            if 1 <= int(p) <= int(t) <= 20 and int(t) > 1:
                return int(p), int(t)
        return 0, 0

    u, v = count(a), count(b)
    same = bool(u[1] and v == (u[0] + 1, u[1]))
    restart = bool(v[0] == 1 and title)
    office_copy = bool(re.search("고객(보관)?용|본인용|교부용", h[:65]))
    return dict(
        back=back or continued,
        sequence=same,
        restart=restart,
        form=title and numbered,
        copy=office_copy,
        title=title,
        terms=bool("약관" in h[:50] and "제1조" in h),
        annex=bool(re.match("^[^가-힣]{0,4}(개인정보|구비서류|작성요령|유의사항)", h)),
    )


def decide(r):
    fast = revise(r, r["tags"])
    out = []
    for b, s, p, q, ev, tag in zip(
        fast,
        r["signals"],
        r["scores"],
        r["expanded"],
        r["evidence"],
        r["tags"],
        strict=True,
    ):
        if not all(math.isfinite(v) and 0 <= v <= 1 for v in (p, q)):
            raise ValueError("invalid scores")
        cut, why = b["split"], "fast"
        if ev["text"]:
            if s["back"] or s["sequence"]:
                cut, why = 0, "continuation"
            elif s["copy"] and not cut:
                why = "counterpart"
            elif tag == "notice" or ev["appendix"]:
                cut, why = 0, "attachment"
            elif s["restart"] or s["form"] and max(p, q) >= 0.62:
                cut, why = 1, "new_form"
            elif s["terms"] and tag == "ambiguous":
                cut, why = 1, "independent"
            elif (
                q > 0.90
                and p > 0.65
                and s["title"]
                and not s["annex"]
                and not s["copy"]
            ):
                cut, why = 1, "start_agreement"
            elif q < 0.08 and not (s["title"] or s["terms"]):
                cut, why = 0, "body_agreement"
        review = bool(b["review"] or cut or cut != b["split"] or abs(p - q) > 0.65)
        out.append(dict(split=cut, review=review, reason=why))
    return out
