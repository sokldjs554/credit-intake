"""Bounded page neighbourhood with explicit review of competing evidence."""

import re
from stage54.evidence import signals, TITLE
from stage52.continuity import norm


def clean(t):
    return re.sub("[^가-힣A-Z0-9]", "", norm(t))


def key(s):
    t = clean(s)
    match = TITLE.search(t[:70])
    return t[max(0, match.start() - 9) : match.end()] if match and match.start() >= 3 else ""


def propose(pages, text, i):
    a, b = pages[i - 1 : i + 1]
    head = b.head
    recent = [clean(p.head) for p in pages[max(0, i - 3) : i]]
    title = key(head)
    # Do not treat a restarting first page as continuation just because titles repeat.
    if b.counter and b.counter[0] == 1 and a.counter and a.counter[0] == a.counter[1]:
        if (
            title
            and title not in recent[-1]
            and not re.search("고객용|보관용|별지|첨부", head[:65])
        ):
            return 1, "completed_sequence"
    if re.match("^(실명확인증|신분증|신분증명|증빙서류|구비서류|작성요령)", head) or re.search(
        "신청서작성(방법|요령|예)", head[:40]
    ):
        return 0, "supporting_material"
    if title and any(title in t for t in recent):
        if (
            re.search("고객용|고객보관용|교부용", head[:80])
            or "신청서" in title
            and any(
                p.head.startswith(("실명", "신분", "금융거래정보", "개인"))
                for p in pages[i - 1 : i]
            )
        ):
            return 0, "original_and_counterpart"
    if a.serial and b.serial == a.serial + 1 and (not title or re.search("제[2-9]조", head[:36])):
        return 0, "continued_folio"
    if a.law and re.match("^(?:수있|합니다|됩니다|아니|경우에|한경우|경우로|[②-⑳])", head):
        return 0, "paragraph_carry"
    # Identical running bands are stronger when both ends of a page match.
    t, u = (norm(n) for n, _ in text[i - 1 : i + 1])
    if (
        min(len(t), len(u)) > 140
        and t[:25] == u[:25]
        and t[-14:] == u[-14:]
        and not b.first_article
    ):
        return 0, "running_bands"
    if head.startswith("위임장") and not re.search("별지|첨부", head[:30]):
        return 1, "standalone_title"
    return None


def refine(text, footer, base):
    if len(base) + 1 != len(text) or not text:
        raise ValueError("inconsistent length")
    pages = [signals(n, h, footer.get(i, "")) for i, (n, h) in enumerate(text)]
    out = []
    for i, row in enumerate(base, 1):
        override = propose(pages, text, i)
        flags = list(row["flags"])
        new = dict(row, flags=flags)
        if override and override[0] != row["split"]:
            new.update(split=override[0], reason=override[1])
            flags.append("context_change")
        if new["split"]:
            flags.append("proposed_start")
        if not new["split"] and pages[i].weak and pages[i - 1].weak:
            flags.append("image_pair")
        new["review"] = bool(row["review"] or flags)
        out.append(new)
    return out
