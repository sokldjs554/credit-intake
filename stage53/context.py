"""Review-only segmentation with page evidence. Never use filenames, URLs, or target lengths."""

from dataclasses import dataclass
import re
from math import isfinite
from stage52.guard import header, transition, MAIN
from stage52.continuity import norm, related


@dataclass(frozen=True)
class Evidence:
    form: object
    side: str
    number: str
    series: tuple
    grams: frozenset
    legal: bool
    edition: bool
    article: bool
    metadata: bool
    label: str


SIDE = re.compile(r"(고객|회원|신청인|본인|계약자|은행|회사|영업점|당사)(?:보관|교부|제출|수령)?용")


def evidence(native, ocr):
    p = header(re.sub(r"신청[(][가-힣]{1,5}[)]서", "신청서", native), ocr)
    s = norm(native)
    head = s[:105] if len(re.findall("[가-힣]", s[:105])) >= 4 else norm(ocr)[:105]
    edge = head + " " + s[-92:]
    side = ""
    for m in SIDE.finditer(edge):
        if re.match("을|를|으로|예시|교부", edge[m.end() :]):
            continue
        side = "office" if m[1] in ("은행", "회사", "영업점", "당사") else "client"
        if m[1] != "신청인":
            break
    number = re.search(r"(?<![\d-])\d{1,2}-\d{3}-\d{4}", s[-110:])
    seq = p.counter
    for m in re.finditer(r"\((\d{1,2})-(\d{1,2})\)", s[-115:]):
        total, page = map(int, m.groups())
        if 1 <= page <= total <= 20 and total > 1:
            seq = (page, total)
    match = re.search(r"(?:약관|특약)(?!은관련법령|에따라|의변경|을|에대한|동의)", head[:42])
    legal = bool(match and not re.search("신청서|약정서|청구서|계약서", head[: match.start()]))
    edition = legal and bool(re.search(r"보고일자|개정일자|\[20\d\d[.]|개정.{0,12}시행", head))
    article = bool(re.match(r"^[제]?\d{1,2}조", head))
    body = re.sub("[^가-힣0-9A-Z]", "", SIDE.sub("", s or head))[:900]
    grams = frozenset(body[i : i + 4] for i in range(len(body) - 3))
    meta = bool(
        re.search("개인.{0,5}정보|서명란|본인확인|서류안내|유의사항|기재란|기재사항", head[:25])
    )
    label = re.sub("[^가-힣A-Z0-9]", "", SIDE.sub("", head))
    if re.search("시행령.{0,20}별지", head) and "신청서" in head:
        label = "FORM" + label
    if head.startswith(("이약관을", "이약관에", "본약관을")):
        article = True
    return Evidence(
        p, side, number[0] if number else "", seq, grams, legal, edition, article, meta, label
    )


def reason(hist, cur, v, a, sims):
    prev = hist[-1]
    raw, why = transition([h.form for h in hist], cur.form, v, a, max(sims))
    same = bool(cur.number and prev.number == cur.number)
    seq = cur.series
    if seq and prev.series and seq == (prev.series[0] + 1, prev.series[1]):
        return False, "ordered_pages"
    for ref, similarity in zip(reversed(hist), reversed(sims)):
        if cur.side != "client" or ref.side != "office":
            continue
        common = len(cur.grams & ref.grams) / max(1, len(cur.grams | ref.grams))
        if (
            common >= 0.45
            or similarity >= 0.84
            or (cur.number and cur.number == ref.number)
            or (
                cur.form.kind
                and cur.form.kind == ref.form.kind
                and related(cur.form.stem, ref.form.stem)
            )
        ):
            return False, "client_counterpart"
    if cur.article:
        return False, "article_text"
    if cur.label.startswith("FORM") and prev.label.startswith("FORM") and cur.label != prev.label:
        return True, "different_statutory_form"
    if (
        cur.form.kind == "확인서"
        and hist[0].form.kind == "약정서"
        and hist[0].form.stem[:2]
        and hist[0].form.stem[:2] in cur.label
    ):
        return False, "related_certificate"
    if not cur.form.kind and v > 0.65 and re.search("조정안|합의안|변경안", cur.label[:20]):
        return True, "separate_proposal"
    if same and not (seq and seq[0] == 1 and prev.series and prev.series[0] == prev.series[1]):
        return False, "shared_print_code"
    if cur.legal:
        if cur.side == "client" and any(h.side == "office" for h in hist):
            return False, "client_terms"
        if (
            cur.edition
            and not re.search("부속|첨부|별지", cur.label[:25])
            and (v >= 0.75 or re.search("보고일자|개정일자", cur.label))
        ):
            return True, "dated_terms"
        if why == "terms_restart":
            return True, why
        if (
            prev.side == "client"
            and hist[0].form.kind in MAIN
            and related(hist[0].form.stem, cur.form.stem)
        ):
            return False, "terms_after_copy"
    if (
        why == "repeated_set"
        and cur.form.kind in MAIN
        and not cur.side == "client"
        and prev.legal
        and not related(hist[0].form.stem, cur.form.stem)
    ):
        return True, "different_after_terms"
    if (
        cur.form.kind in MAIN
        and seq
        and seq[0] == 1
        and cur.side != "client"
        and not cur.metadata
        and not cur.form.body
    ):
        return True, "form_start"
    if (
        cur.form.kind in ("확인서", "동의서", "위임장")
        and hist[0].form.kind in MAIN
        and cur.side == "office"
    ):
        return False, "support_part"
    if (
        not cur.form.kind
        and cur.metadata
        and hist[0].form.kind in MAIN
        and not cur.legal
        and not cur.number
    ):
        return False, "details"
    if why == "body" and not cur.form.kind and v > 0.65 and a > 0.5 and not cur.metadata:
        return True, "visual_reset"
    return raw, why


def predict(text, scores, sim):
    pages = [evidence(*p) for p in text]
    base, aux = scores["pair107"], scores["pair143"]
    if (
        not pages
        or len(base) != len(aux)
        or len(base) != len(pages) - 1
        or len(sim) != len(pages)
        or any(len(r) != len(pages) for r in sim)
        or not all(isfinite(v) and 0 <= v <= 1 for v in list(base) + list(aux))
    ):
        raise ValueError("inconsistent packet")
    start = 0
    rows = []
    for i, cur in enumerate(pages[1:], 1):
        v, a = base[i - 1], aux[i - 1]
        split, why = reason(pages[start:i], cur, v, a, sim[i][start:i])
        review = bool(
            cur.legal
            or cur.side == "client"
            or (v >= 0.5) != split
            or (a >= 0.5) != split
            or 0.35 <= v <= 0.65
            or why in ("related_title", "repeated_title", "repeated_set", "details")
        )
        rows.append(dict(split=int(split), reason=why, review=review))
        if split:
            start = i
    return rows
