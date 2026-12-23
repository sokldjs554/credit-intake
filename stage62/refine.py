"""62B: native page role checks, frozen separately after the 62A bank errors."""

import re
from .policy import normalize, FOLIO, CONT
from stage60.policy import is_scan

MAIN = re.compile(r"(보험금|공제금|공제\(보험\)금)청구서(?!류)")
REFERENCE = re.compile(r"이미설정한|기존.{0,10}(표시|내역)|목록및순위|원인계약의표시")
RECEIPT = re.compile(r"(약관|계약서).{0,18}사본.{0,7}수령하였습니까")
SECTION = re.compile(r"^(?:간인)?(?:제[2-9]\d*조|제1\d+조|[②-⑳]|[2-9][.])")


def roles(pages):
    out = []
    for text in pages[1:]:
        h = normalize(text)[:230]
        claim = MAIN.search(h[:50])
        ref = bool(REFERENCE.search(h[:32]))
        receipt = bool(RECEIPT.search(h[:76]) and "설명" in h[:130])
        head = bool(
            claim
            and not FOLIO.search(h[:65])
            and not CONT.search(h[:32])
            and not re.search("동의서|위한|구비서류|작성예시", h[: claim.start()])
            and re.search("제출|피공제자|피보험자|청구내용|인적사항", h[claim.end() :])
        )
        out.append(
            dict(
                native=not is_scan(text),
                reference=ref,
                receipt=receipt,
                main=head,
                article=bool(SECTION.match(h)),
                legal_intro=bool(
                    re.search("은행은.{0,60}설명.{0,35}(?:교부|사본)", h[:128])
                ),
                terms=bool(
                    re.search("계약서|약정서|동의서|청구서|신청서|약관", h[:65])
                ),
            )
        )
    return out


def refine(r, extra):
    out = []
    for old, a, f, x in zip(r["before"], r["after"], r["features"], extra, strict=True):
        y = a.copy()
        if x["native"]:
            if x["reference"] or x["receipt"]:
                y.update(split=0, reason="contract_reference", review=True, level=4)
            elif x["main"] and not f["continuation"] and not a["split"]:
                y.update(
                    split=1, reason="form_before_instructions", review=True, level=4
                )
            elif old["split"] == a["split"] and a["review"] and a["level"] < 5:
                intro = (
                    a["split"] and f["deal"] and x["legal_intro"] and not f["repeated"]
                )
                article = (
                    not a["split"]
                    and x["article"]
                    and not x["terms"]
                    and not f["private"]
                )
                if intro or article:
                    y.update(
                        level=2,
                        review=False,
                        reason="aligned_intro" if intro else "continuing_article",
                    )
        out.append(y)
    return out
