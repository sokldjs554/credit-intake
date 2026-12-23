"""Page-content evidence only. No source, issuer, page index or answer inputs."""
import re
from stage60.policy import is_scan
from stage62.policy import normalize

REFERENCE = re.compile(
    r"다음(?:의)?(?:거래)?약정서에의한|원(?:약정|계약)서상.{0,8}(?:채무|표시)"
    r"|기설정한.{0,10}(?:표시|목록)|(?:계약|채권)의표시"
)
HEADING = re.compile(r"^[^가-힣]{0,8}([가-힣]{2,16}?(?:약정서|계약서|약관))")
NUMBERED = re.compile(r"^(?:제[2-9]\d*조|[2-9][.)][가-힣]{2,12}[:：])")
CREDIT = re.compile(r"(개인|기업)(?:\(신용\)|신용)?정보(?:및기업\(신용\)정보)?의?(수집|제[3삼]자|제공|조회)")
RECIPIENT = re.compile(r"귀하|귀중|제출용|귀행|귀기관")
STAMP = re.compile(r"대한민국정부인지세|수입인지")
FORM = re.compile(r"^[\[【<〈](?:별지|별표|서식|붙임)[제0-9호서식.\-]+[\]】>〉]")
LABEL = re.compile(r"신청서|계획서|동의서|진단|보고서|현황|발급번호|약속")


def features(texts, wide):
    previous = set()
    rows = []
    for i, (native, short) in enumerate(texts):
        scan = is_scan(native)
        views = [normalize(v)[:200] for v in
                 ((short, wide.get(i, "")) if scan else (native,)) if v]
        titles = {m[1] for s in views if (m := HEADING.match(s))}
        if i:
            repeated = bool(previous & titles)
            # A complete new preamble takes precedence over a running title.
            opening = any(re.search("말미에기재|귀중|년월일|수입인지|제1조[(【]", s[:75])
                          for s in views)
            credit = [s for s in views if CREDIT.search(s[:35])
                      and not re.search("보험금|공제금|제출서류|작성예", s[:60])]
            strong = any(re.search(r"동의서|에대한동의", s[:54]) and
                         (RECIPIENT.search(s[:105]) or FORM.match(s)) for s in credit)
            rows.append(dict(
                reference=any(bool(REFERENCE.search(s[:48])) for s in views),
                running=repeated and not opening,
                clause=bool(previous) and any(bool(NUMBERED.match(s)) for s in views),
                credit=strong,
                new_form=any(bool(FORM.match(s) and LABEL.search(s[:52])) for s in views),
                weak_credit=scan and any("필수" in s[:40] and RECIPIENT.search(s[:108])
                                         for s in credit) and not strong,
                stamp=scan and any(STAMP.search(s[:60]) and
                                   re.search("대출|자서확인|약정", s[:106]) for s in views),
            ))
        previous = titles
    return rows


def decide(old, baseline, signals):
    result = []
    for prior, base, f in zip(old, baseline, signals, strict=True):
        y = prior.copy()
        reason = None
        if f["credit"] or f["new_form"]:
            y["split"] = 1
            reason = "consent_heading" if f["credit"] else "numbered_form"
        elif f["reference"] or f["running"] or f["clause"]:
            y["split"] = 0
            reason = ("body_reference" if f["reference"] else
                      "running_heading" if f["running"] else "numbered_clause")
        elif f["weak_credit"] or f["stamp"]:
            # Never promote a damaged heading or stamp alone to a boundary.
            reason = "unclear_consent" if f["weak_credit"] else "stamp_area"
        if reason:
            y["reason"] = reason
        if (y["split"] != prior["split"] or y["split"] != base["split"]
                or f["weak_credit"] or f["stamp"]):
            y.update(review=True, level=max(4, y["level"]))
        result.append(y)
    return result
