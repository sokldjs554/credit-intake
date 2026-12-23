"""Separate heading evidence from references in body text. Input is page text only."""

import re
from stage61.policy import clean

PRIVATE = re.compile("[\ue000-\uf8ff\U000F0000-\U000FFFFD\U00100000-\U0010FFFD]")
CLAIM = re.compile(r"(?:보험금|공제금|보험급여)청구서(?!류)")
CONSENT = re.compile(r"(?:보험금|공제금|공제\(보험\)금).{0,10}위한.{0,21}동의서")
FOLIO = re.compile(
    r"(?:청구서|신청서)[(\[]?[2-9]/[2-9]|^(?:뒷면|이면|뒤쪽)|청구서.{0,6}별첨"
)
CONT = re.compile(
    "^제[0-9]+조|^[(]?[2-9][.)]|^작성요령|양식예시|작성예시|참고용|제출서류목록"
)
DEAL = re.compile(
    r"(?:거래|담보|대출|약관|설정|보증|채무|추가|여신|대여|채권|외환|질권|저당|대출금|채무인수|서비스).{0,14}(?:약정서|계약서|변경합의서)"
)
NOTICE = re.compile(r"^.{0,18}은행은.{0,60}(?:설명|중요한내용|사본|교부)")
BACK = re.compile(r"^.{0,5}(신청서|신고서|청구서)(이면|뒷면|뒤쪽)")
LINK = re.compile(
    "청구서류|첨부|제출|작성후|함께|인적사항|피보험자|청구사유|청구내용|수익자"
)
SECTION = re.compile(
    "제공항목|조회에관한사항|제공에관한사항|조회대상|제공받는자|국외제공|수집이용항목"
)


def normalize(s):
    return PRIVATE.sub("", clean(s[:1200])).replace("\u200b", "")


def evidence(texts, wide):
    result = []
    in_claim = False
    previous_prefix = None
    age = 0
    had_consent = False
    for i, (native, short) in enumerate(texts):
        raw = clean(native[:1200])
        scan = sum("가" <= c <= "힣" for c in raw[:120]) < 5
        views = [
            normalize(t)[:230]
            for t in ([short, wide.get(i, "")] if scan else [native])
            if t
        ]
        claims = attached = deal = back = continuation = clause = weak = section = False
        for h in views:
            title = CLAIM.search(h[:75])
            agreement = CONSENT.search(h[:95])
            more = bool(FOLIO.search(h[:55]) or CONT.search(h[:28]))
            continuation |= more
            if (
                title
                and not more
                and (not agreement or title.start() < agreement.start())
            ):
                claims |= title.start() <= 26 or bool(LINK.search(h[:155]))
            if agreement and (not title or agreement.start() < title.start()):
                attached |= agreement.start() < 43 and not re.search(
                    "제출|첨부|구비서류", h[: agreement.start()]
                )
            weak |= bool(
                re.search("인적사항.{0,15}보상안내|피보험자.{0,10}인적사항", h[:112])
            )
            section |= bool(SECTION.search(h[:26]))
            back |= bool(
                (BACK.search(h[:22]) or re.match("^.{0,3}뒷면", h[:8]))
                and ("작성" in h[:95] or "요령" in h[:95])
            )
            notice = NOTICE.search(h[:100]) or re.search(
                r"약정서상.{0,30}설명.{0,60}사본.{0,8}교부", h[:125]
            )
            # Generic introduction can mention the agreement before the actual title.
            start = DEAL.search(h[:42])
            delayed = notice and DEAL.search(h[notice.end() : 180])
            legal = bool(start or delayed)
            opening = bool(
                notice
                or re.search(
                    r"년월일|귀중|본약정|수신|은행용|채권자|채무자|본인.{0,10}은행|본계약",
                    h[:125],
                )
            )
            clause |= bool(notice)
            deal |= bool(
                legal
                and opening
                and not more
                and not re.search(
                    "고객용|고객보관용|사본용|작성방법|유의사항|하여야할서류", h[:36]
                )
            )
        identity_start = bool(
            scan
            and had_consent
            and weak
            and not attached
            and not continuation
            and any("성명" in t and ("보상안내" in t or "청구내용" in t) for t in views)
        )
        # Some loan forms repeat a heading on every page of the contract.
        prefix = views[0][:24] if views else ""
        repeated = bool(len(prefix) == 24 and prefix == previous_prefix)
        previous_prefix = prefix
        if i:
            result.append(
                dict(
                    scan=scan,
                    private=bool(PRIVATE.search(raw[:180])),
                    new_claim=claims or identity_start,
                    linked=bool(in_claim and attached and not claims),
                    consent=attached,
                    deal=deal and not repeated,
                    notice=clause,
                    back=back,
                    continuation=continuation,
                    identity=weak,
                    section=bool(in_claim and section),
                    repeated=repeated,
                )
            )
        if claims or weak:
            age = 0
            in_claim = True
            had_consent = False
        elif deal or back:
            in_claim = False
            had_consent = False
        elif attached:
            had_consent = True
        else:
            age += 1
            if age > 8:
                in_claim = False
                had_consent = False
    return result


def decide(before, features):
    out = []
    for b, f in zip(before, features, strict=True):
        split = b["split"]
        level = b["level"]
        reason = "retain"
        if f["back"]:
            split = 0
            reason = "instructions"
        elif f["new_claim"] and not f["continuation"]:
            split = 1
            reason = "claim_first"
        elif f["linked"]:
            split = 0
            reason = "claim_attachment"
        elif f["deal"]:
            split = 1
            reason = "contract_start"
        changed = split != b["split"]
        # Keep disagreements and uncertain readings on the reviewer's list.
        if (
            changed
            or f["private"]
            or f["notice"]
            or (f["repeated"] and split)
            or f["identity"]
            or f["deal"]
            or f["back"]
            or (f["consent"] and not f["linked"])
        ):
            level = max(level, 4)
        elif (
            f["linked"]
            and not split
            and b["reason"] == "attached_claim_consent"
            and not f["new_claim"]
            and level < 5
        ):
            level = 2
        out.append(dict(split=split, level=level, review=level >= 3, reason=reason))
    return out
