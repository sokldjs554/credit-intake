"""Identifier OCR on isolated header cells. Log only box and normalized code."""
import re
import unicodedata

ROMAN=('I','II','III','IV','V','VI','VII','VIII','IX','X')
def parse(text):
    compact=re.sub(r'\s+','',unicodedata.normalize('NFKC',text)).replace('–','-')
    m=re.match(r'^[^가-힣A-Za-z0-9]{0,4}(공고|양식|붙임|서식|별지|별첨|첨부|필수)[제호:._-]{0,4}([1-9]\d?(?:-[1-9]\d?)?|[IVX]{1,4})(?![-\dIVX])',compact)
    if not m:
        return ''
    prefix,n=m.groups()
    if n in ROMAN:
        n=str(ROMAN.index(n)+1)
    elif not n[0].isdigit():
        return ''
    return prefix+n
