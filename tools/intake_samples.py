"""Fictional Korean development PDFs. Only the evaluation harness imports the generator."""
from PIL import Image, ImageDraw
from tools.sample_forms import render, font
from tools.demo_split import make_pdf

LENGTHS = [('application',3),('business',1),('financial',4),('tax',1),('account',4)]
CASES = ('normal','mixed','expired','wrong_company','no_unit','hidden')


TRAIN = [('가상 '+name, str(601101+i),f'{41+i},000 천원') for i,name in enumerate(
         ('가을','여울','은하','가람','봄날','푸른'))]
DEV = ('가상 나무','120300','32,000 천원')
TEST = [('가상 '+name, str(831201+i), f'{54+i},000 천원') for i,name in enumerate(
        ('하늘','누리','다온','한결','마루','샘물','기린','아침'))]


def pages(case, company=DEV, style=0):
    assert case in CASES
    sections = LENGTHS.copy()
    if case=='mixed':
        sections.insert(1,('application',2))
    for i,(kind,n) in enumerate(sections):
        other = (case=='mixed' and i==1) or (case=='wrong_company' and kind=='business')
        name = '가상 바다' if other else company[0]
        number = '720303' if other else company[1]
        fields = {
            'application':[('기업번호',number),('상호',name),('대표자','가상 대표'),
                           ('신청일','2026-12-15'),('신청금액',company[2])],
            'business':[('기업번호',number),('상호',name),('대표자','가상 대표')],
            'financial':[('기업번호',number),('결산일','2025-12-31'),
                         ('매출액','45' if case=='no_unit' else '45 백만원')],
            'tax':[('발급일','2026-12-01'),('만료일','2026-12-14' if case=='expired' else '2026-12-15')],
            'account':[('기업번호',number),('예금주',name),('시작일','2026-11-01'),('종료일','2026-12-15')]
        }[kind]
        for j in range(1,n+1):
            im = render(kind,name,j,n).resize((1008,1410),Image.Resampling.NEAREST)
            d = ImageDraw.Draw(im)
            if style:
                d.rectangle((48,40,963,143),'white')
                d.text((59,43),'가상 서류  /  기업 접수 확인용',font=font(36,True),fill='#7e2140')
                d.line((54,141,955,141),'#7e2140',6)
            d.rectangle((616,300,970,398),'white')
            if j==1:
                d.rectangle((41,505,970,1220),'white')
                for k,(label,value) in enumerate(fields):
                    y=516+126*k
                    d.rectangle((54,y,332,y+118),'#f8ebf0' if style else '#f0f3fc')
                    d.text((75,y+20),label,font=font(47),fill='#151e46')
                    d.text((368,y+20),value,font=font(47),fill='#151e46')
                    d.line((54,y+119,953,y+119),'#d5d7ea',2)
            if case=='hidden' and kind=='financial' and j==2:
                im.paste('white',(750,1263,996,1377))
            yield im


def sample(case, company=DEV, style=0):
    return make_pdf(list(pages(case,company,style)))
