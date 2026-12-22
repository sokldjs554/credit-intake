"""A second look at native-text boundaries. Keep every change in the review queue."""

import re
from math import isfinite


def attachment(heads):
    result = []
    for i, title in enumerate(heads):
        if not i:
            continue
        hit = False
        # A notice and a following full text share their terms title, even after intervening tables.
        topic = re.search(r"([가-힣A-Z0-9]{4,})약관", title[:50])
        if (
            topic
            and "제1조" in title[:110]
            and not re.search("공시|대비표", title[:50])
        ):
            stem = topic[1][-8:] + "약관"
            for prev in reversed(heads[max(0, i - 6) : i]):
                if stem in prev[:100] and re.search(
                    "개정|신.?구조문|대비표|변경공시|공시사항", prev[:100]
                ):
                    hit = True
                    break
                if "제1조" in prev[:65] or re.search("신청서|계약서|동의서", prev[:35]):
                    break
        result.append(hit)
    return result


def decide(previous, scores, evidence):
    out = []
    for base, q, e in zip(previous, scores, evidence, strict=True):
        if (
            not isfinite(q)
            or not 0 <= q <= 1
            or any(
                type(e[k]) != bool for k in ["text", "notice", "consent", "appendix"]
            )
        ):
            raise ValueError("invalid evidence")
        old = base["split"]
        if not e["text"]:
            pred, why = old, "fallback"
        elif old and e["consent"]:
            pred, why = 1, "consent"
        elif e["appendix"]:
            pred, why = 0, "running_appendix"
        elif e["notice"]:
            pred, why = 0, "notice_terms"
        elif base["reason"] == "protected":
            pred, why = old, "protected"
        else:
            pred, why = int(q >= 0.5), "layout"
        flags = []
        if pred:
            flags.append("start")
        if old != pred:
            flags.append("change")
        if e["text"] and 0.15 <= q <= 0.85:
            flags.append("uncertain")
        if e["notice"]:
            flags.append("notice")
        if base["review"]:
            flags.append("prior_review")
        out.append(dict(split=pred, reason=why, review=bool(flags), flags=flags))
    return out
