"""Small fictional form images for testing tensor input only."""
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache

import base64
import lzma


@lru_cache
def font(size, bold=False):
    weight = 'Bold' if bold else 'Regular'
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+weight+'.ttc',size,index=1)


def render(kind, company, page, total):
    titles = {'application':'기업 여신 신청서', 'business':'사업자등록증', 'financial':'재무제표',
              'tax':'납세증명서', 'account':'거래내역서'}
    ink = '#151e46'
    blue = '#2548ae'
    im = Image.new('RGB',(336,470),'white')
    d = ImageDraw.Draw(im)
    def label(x,y,s,n=12,color=ink,bold=False):
        d.text((x,y),s,font=font(n,bold),fill=color)
    d.rectangle((18,16,37,34),blue)
    label(46,15,'기업금융   /   입력 검사용 견본',12,blue,True)
    label(253,15,'가상 자료',12,'#c64c21',True)
    d.line((18,47,318,47),ink,2)
    label(18,57,titles[kind],25,ink,True)
    label(18,105,company,15,blue,True)
    label(212,106,'2026. 12. 14.',13)
    if kind in ('financial','account'):
        cols = ['계정','당기','전기'] if kind=='financial' else ['거래일','입금','출금']
        for i in range(10):
            y=144+24*i
            if not i or i%2==0:
                d.rectangle((18,y,318,y+24),ink if not i else '#f0f3fc')
            d.line((18,y+24,318,y+24),'#d5d7ea')
            values = cols if not i else [f'{page}월 {i:02}일' if kind=='account' else f'항목 {i:02}',
                       f'{(page*7+i)*1000:,}',f'{(page*6+i)*1000:,}']
            for j,value in enumerate(values):
                label(28+100*j,y+3,value,12,ink if i else 'white',not i)
    else:
        section = {'application':['기업 현황','신청 내역','자금 사용 계획'][page-1],
                   'tax':'납세 내역', 'business':'등록 사항'}[kind]
        label(18,143,section,15,ink,True)
        d.line((18,170,318,170),blue,2)
        for j,(key,value) in enumerate([('법인명',company),('사업장','가상시 예시구'),('업종','제조업'),('기준일','2026년 12월 14일')]):
            y=172+38*j
            d.rectangle((18,y,110,y+36),'#f0f3fc')
            label(29,y+8,key,13)
            label(120,y+8,value,13)
            d.line((18,y+37,318,y+37),'#d5d7ea')
        label(18,358,'문서 처리 기능을 확인하기 위한 가상 서식입니다.',12)
    d.line((18,417,318,417),ink,1)
    label(18,427,'연습용   ·   증빙 효력 없음',12,blue)
    label(276,427,f'{page} / {total}',13,ink,True)
    return im


def pack(groups):
    contents = {}
    for pages in groups:
        for i,p in enumerate(pages):
            if p['key'] in contents:
                continue
            doc = p['doc']
            company = ('가상 가람' if doc.startswith('r1') else '가상 누리') + ('상사' if doc[-1] in 'FG' else '산업')
            page = sum(q['doc']==doc for q in pages[:i+1])
            total = sum(q['doc']==doc for q in pages)
            img = render(p['kind'],company,page,total)
            contents[p['key']] = img.tobytes()
    data = b''.join(contents.values())
    return list(contents), base64.b64encode(lzma.compress(data,preset=3)).decode()
