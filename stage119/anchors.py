"""Use the text layer only when present. Keep booleans, never the page text."""
import re
from unicodedata import normalize

LABEL=re.compile(r'(?:별지|별첨|붙임|서식|첨부|양식)제?([0-9]{1,2})(?![0-9])')
TITLE=re.compile(r'^[가-힣A-Za-z0-9]{0,18}(?:신청서|약정서|확인서|동의서|서약서|계약서|계획서|소개서|기술서|신고서|보증서|증명서|보고서|위임장|청구서|지원서|확약서|협약서|공적조서|명단|각서)$')
PAGE=re.compile(r'(?:제)?([0-9]{1,2})(?:쪽|페이지)(?:중|PAGE)?')


def clean(s):
    return re.sub('[^가-힣A-Z0-9]','',normalize('NFKC',s).upper())


def describe(text):
    lines=[s for s in map(clean,text.splitlines()) if s]
    top=''.join(lines)[:70]
    number=LABEL.search(top[:36])
    page=PAGE.match(top[:15])
    return dict(number=number[0] if number else '',title=any(TITLE.fullmatch(l) for l in lines[:2]),
                close=bool(re.search('귀하|귀중|서명또는인|날인|서명인',''.join(lines)[-210:])),
                inside=top.startswith(('뒷면','뒤쪽','계속')) or bool(page and int(page[1])>1))


def pair(a,b):
    return dict(serial=bool(b['number'] and a['number']!=b['number']),
                standalone=b['title'],closing=a['close'],inside=b['inside'])


def extract(pdf):
    import fitz
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        data=[describe(p.get_text(sort=True)) for p in doc]
    return [pair(a,b) for a,b in zip(data,data[1:])]
