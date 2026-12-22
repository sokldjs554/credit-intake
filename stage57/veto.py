"""Confirm, or send an existing cut back to review. Never originate a new cut."""

import re


def relation(heads):
    titles = [h.replace("이용약관", "약관") for h in heads]
    out = []
    for i, h in enumerate(titles[1:], 1):
        tag = "none"
        m = re.search("([가-힣A-Z0-9]{4,})약관", h[:50])
        if (
            m
            and ("제1조" in h or "약관이약관은" in h)
            and not re.search("개정안|대비표|변경공시|공시사항", h[:50])
        ):
            topic = m[1][-8:] + "약관"
            for past in reversed(titles[max(0, i - 6) : i]):
                if topic in past and re.search("개정|대비표|공시|변경안내", past):
                    tag = (
                        "notice"
                        if re.search("공시사항|변경공시|주요내용|개정배경", past)
                        else "ambiguous"
                    )
                    break
                if "제1조" in past[:60] or re.search("신청서|동의서|계약서", past[:35]):
                    break
        out.append(tag)
    return out


def revise(record, tags):
    output = []
    for b, p, e, tag in zip(
        record["before"], record["scores"], record["evidence"], tags, strict=True
    ):
        if tag not in ("notice", "ambiguous", "none") or not 0 <= p <= 1:
            raise ValueError("bad relation")
        reason = "retain"
        if b["split"] and e["text"] and not e["consent"] and tag != "ambiguous":
            if tag == "notice":
                reason = "attached"
            elif e["appendix"]:
                reason = "appendix"
            elif p < 0.2:
                reason = "low_score"
        change = reason != "retain"
        output.append(
            dict(
                split=0 if change else b["split"],
                review=bool(change or b["review"] or tag != "none"),
                reason=reason,
            )
        )
    return output
