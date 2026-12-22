"""Second version. Retain v1 output separately, including its regressions."""

import re
from .context import evidence, predict, MAIN
from stage52.continuity import norm, related


def refine(text, scores, sim, old):
    initial = predict(text, scores, sim)
    pages = [evidence(*t) for t in text]
    out = []
    start = 0

    def series_code(i):
        s = norm(text[i][0])[-105:]
        return set(re.findall(r"([A-Z]{4,})[A-Z0-9]*_\d{2}_\d{6}", s))

    for i, row in enumerate(initial, 1):
        prev, p = pages[i - 1 : i + 1]
        root = pages[start]
        head = norm(text[i][0])[:120]
        same_family = bool(series_code(i) & series_code(i - 1)) or any(
            a.startswith(b[:4]) for a in series_code(i) for b in series_code(i - 1)
        )
        override = None
        if row["reason"] == "form_start" and old[i - 1]["reason"] in (
            "related_title",
            "repeated_title",
            "title_variant",
            "office_repeat",
        ):
            override = 0, "internal_number_reset"
        elif (
            row["reason"] == "terms_restart"
            and prev.legal
            and p.legal
            and root.form.kind in MAIN
            and p.label[:3] == root.label[:3]
            and len(root.label) > 4
        ):
            override = 0, "product_appendix"
        elif p.legal and same_family:
            override = 0, "shared_series"
        elif (
            p.legal
            and not row["split"]
            and "고객용" in head
            and re.search("법인고객용|개인고객용|기업고객용", head)
            and not related(root.form.stem, p.form.stem)
            and "제1조" in head
        ):
            override = 1, "audience_not_copy"
        elif (
            prev.legal
            and p.form.body
            and re.search("(?:대출|거래|여신)약정서", head[:28])
            and re.search("^※?은행은", head)
        ):
            override = 1, "next_contract"
        elif (
            not p.form.kind
            and p.metadata
            and root.form.kind in MAIN
            and not p.number
            and not p.legal
        ):
            override = 0, "personal_details"
        if override:
            split, reason = override
            row = dict(split=split, reason=reason, review=True)
        if row["split"]:
            start = i
        out.append(row)
    return out
