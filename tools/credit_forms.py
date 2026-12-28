"""Print masters for the viewer. Deliberately separate from the frozen stage 21 fixtures."""
from math import pi, sin
from PIL import Image, ImageDraw
from tools.demo_split import make_pdf
from tools.intake_samples import LENGTHS
from tools.sample_forms import font

INK = '#241f1b'
MUTED = '#6d635b'
LINE = '#ded8d0'
STYLES = {
    'application': ('기업 여신 신청서', 'A', '#dc4922', '#fff2e9', '기업 현황'),
    'business': ('사업자등록증', 'B', '#7754ac', '#f5f0fc', '등록 사항'),
    'financial': ('재무제표', 'C', '#a76a14', '#fff7df', '결산 요약'),
    'tax': ('납세증명서', 'D', '#ab4062', '#ffeff4', '증명 기간'),
    'account': ('거래내역서', 'E', '#307c92', '#e9f6fa', '계좌 정보'),
}


def money(n):
    return f'({-n:,})' if n < 0 else f'{n:,}'


def draw(kind, name, fields, page, total, hidden=False):
    from tools.statement_data import (accounts, funding, transactions, LABELS, TITLES,
                                      SUBTOTALS, TOTALS)
    title, letter, accent, wash, section = STYLES[kind]
    im = Image.new('RGB', (1008, 1410), 'white')
    d = ImageDraw.Draw(im)
    data = dict(fields)
    number = data.get('기업번호')
    formal = kind in ('tax', 'business')
    bank = kind == 'account'
    fin = kind == 'financial'

    def txt(x, y, text, size=30, bold=False, color=INK, anchor='lm'):
        d.text((x, y), text, fill=color, font=font(size, bold), anchor=anchor)

    def line(y, fill=LINE, width=2):
        d.line((60, y, 948, y), fill, width)

    def band(y, end, fill=wash):
        d.rectangle((60, y, 948, end), fill)

    def pair(y, tag, val):
        txt(80, y, tag, 26, True, MUTED)
        txt(340, y, val, 28)
        line(y+32)

    def section_title(y, label, units=''):
        txt(60, y, label, 32, True)
        txt(946, y, units, 24, False, MUTED, 'rm')
        line(y+33, INK, 3)

    def small_table(y, columns, rows, step=64):
        for i, cells in enumerate(rows):
            yy = y + step*i
            last = i == len(rows)-1
            if not i or last:
                band(yy, yy+step-1, wash if not i else '#faf8f5')
            for j, (x, cell) in enumerate(zip(columns, cells, strict=True)):
                txt(abs(x), yy+step//2, str(cell), 26 if not i else 28, not i or last,
                    accent if not i else INK, 'rm' if x < 0 else 'lm')
            line(yy+step)

    if formal:
        d.rectangle((30, 23, 978, 1382), outline=accent, width=3)
        d.rectangle((38, 31, 970, 1374), outline=LINE, width=1)
    stripe = {'financial':'결산 보고', 'account':'계좌 조회', 'tax':'납세 확인',
              'application':'여신 신청', 'business':'사업자 정보'}[kind]
    for y in (51, 66, 81):
        d.polygon([(63,y+9),(82,y),(112,y),(93,y+9)], accent)
    txt(131, 70, '기업금융', 35, True)
    d.line((282, 55, 282, 88), LINE, 3)
    txt(307, 70, stripe, 29, color=MUTED)
    txt(745, 70, f'{letter}   /   {page:02}', 25, color=MUTED, anchor='rm')
    d.rounded_rectangle((807,40,947,102), radius=6, fill=wash)
    txt(877, 69, '견 본', 30, True, accent, 'mm')
    line(137)
    if page == 1:
        # Title and row windows are shared by the live OCR and the static viewer.
        txt(58, 227, title, 69, True)
        if fin or bank:
            txt(62, 338, name, 36, True)
            txt(946, 338, '2025. 01. 01  –  2025. 12. 31' if fin else '기업 보통예금    ••••  '+number[-4:],
                28, color=MUTED, anchor='rm')
            line(395)
        elif formal:
            txt(62, 345, name, 38, True)
            txt(946, 345, '법인사업자' if kind=='business' else '금융기관 제출용', 28, color=accent, anchor='rm')
            line(395)
        else:
            txt(62, 352, name, 41, color=MUTED)
            for i in range(11):
                points = [(562+j*2.1, 360+(i-5)*4.8+23*sin(j/183*2*pi+i*.26)) for j in range(184)]
                d.line(points, accent, 2)
        txt(62, 458, '01', 35, True, accent)
        txt(128, 458, section, 37, True)
        txt(945, 460, {'application':'운전자금', 'financial':'제 8 기', 'business':'제조업',
            'account':'원화 계좌', 'tax':'국세'}[kind], 28, color=MUTED, anchor='rm')
        line(509, INK, 4)
        for k, (label, value) in enumerate(fields):
            y = 516 + 126*k
            txt(82, y+57, label, 39, color='#584f47')
            d.text((368, y+20), value, font=font(47), fill=INK)
            line(y+119)
        if fin:
            bs, pnl, cf = accounts(number)
            section_title(949, '주요 재무 지표', '단위  ·  천원')
            small_table(984, [80,-635,-922], [('구분','당기','전기'),
                        ('자산총계',*map(money,bs[6])), ('영업이익',*map(money,pnl[8])),
                        ('당기순이익',*map(money,pnl[-1]))], 55)
        if bank:
            opening, rows = transactions(number)
            band(1057, 1201)
            for i,(tag,val) in enumerate([('기초 잔액',opening),('거래 건수',len(rows)),('기말 잔액',rows[-1][-1])]):
                x = 205+i*298
                txt(x,1094,tag,25,True,accent,'mm')
                txt(x,1153,money(val)+('건' if i==1 else '원'),31,True,INK,'mm')
        if formal:
            if kind=='business':
                pair(933,'개업 연월일','2018년  01월  02일')
                txt(82,1019,'사업장 소재지',26,True,MUTED)
                txt(340,1019,'가상시 예시구 산업로 12',28)
                txt(82,1091,'업태 / 종목',26,True,MUTED)
                txt(340,1091,'제조업 / 산업용 부품',28)
                txt(82,1174,'가상 사업자 등록 정보',27,False,accent)
            else:
                pair(819,'사용 목적','기업 여신 신청')
                pair(895,'납세자 구분','법인사업자')
                txt(80,1004,'발급일 현재 체납액이 없음을 확인합니다.',30,True)
                txt(80,1073,'유효기간이 지난 경우 다시 발급받으십시오.',26,color=MUTED)
                txt(80,1165,'가상 세무 담당부서',28,True,accent)
            d.rectangle((776,1052,927,1200),outline=accent,width=4)
            d.rectangle((784,1060,919,1192),outline=accent,width=2)
            for j,ch in enumerate('가상견본'):
                txt(821+61*(j%2),1091+63*(j//2),ch,49,True,accent,'mm')
    elif fin:
        idx = page - 2
        values = accounts(number)[idx]
        txt(504,228,TITLES[idx],56,True,INK,'mm')
        txt(504,304,'제 8 기  2025년 12월 31일 현재' if not idx else '제 8 기  2025년 01월 01일부터 12월 31일까지',
            26,False,MUTED,'mm')
        txt(504,348,'제 7 기  2024년 12월 31일 현재' if not idx else '제 7 기  2024년 01월 01일부터 12월 31일까지',
            26,False,MUTED,'mm')
        txt(60,409,'회사명   '+name,26,True)
        txt(946,409,'단위  ·  천원',25,False,MUTED,'rm')
        band(443,498,wash)
        for x, label in ((250,'계정과목'),(580,'제 8 기  (당기)'),(823,'제 7 기  (전기)')):
            txt(x,470,label,26,True,INK,'mm')
        line(442,INK,3)
        line(498,INK)
        step = 45 if not idx else 51
        for i,(label,amounts) in enumerate(zip(LABELS[idx], values, strict=True)):
            major = i in TOTALS[idx]
            strong = major or i in SUBTOTALS[idx]
            y = 499+i*step
            if major:
                band(y,y+step-2,wash)
            elif strong:
                band(y,y+step-2,'#faf8f3')
            txt(74 if strong else 104,y+step//2,label,25,strong,INK)
            for col,num in zip([680,927],amounts):
                txt(col,y+step//2,money(num),26,strong,accent if major else INK,'rm')
            line(y+step-1,LINE,1)
        for x in (452,700):
            d.line((x,445,x,y+step-1),LINE,1)
        line(y+step,INK,2)
    elif bank:
        opening, rows = transactions(number)
        start = (page-2)*10
        chunk = rows[start:start+10]
        begin = rows[start-1][-1] if start else opening
        txt(60,224,'입출금 거래내역',52,True)
        txt(60,317,name+'   ·   기업 보통예금',27,True)
        txt(945,317,'2026. 11. 01  –  2026. 12. 15',26,False,MUTED,'rm')
        txt(60,389,'이월 잔액    '+money(begin)+'원',28,True,accent)
        txt(945,389,'단위  ·  원',24,False,MUTED,'rm')
        line(432,INK,3)
        band(434,492)
        for x,v in [(77,'거래일'),(215,'적요'),(-539,'출금액'),(-734,'입금액'),(-932,'거래 후 잔액')]:
            txt(abs(x),462,v,24,True,accent,'rm' if x<0 else 'lm')
        for i,(day,memo,out,credit,bal) in enumerate(chunk):
            y=493+i*58
            if i%2:
                band(y,y+56,'#f7fafb')
            txt(76,y+28,day.strftime('%m.%d'),26)
            txt(215,y+28,memo,26)
            for x,val in [(539,out),(734,credit),(932,bal)]:
                txt(x,y+28,money(val) if val else '–',26,False,accent if x==734 and val else INK,'rm')
            line(y+57,LINE,1)
        band(1074,1144)
        txt(78,1108,'이 페이지 합계',25,True)
        for x,val in [(539,sum(t[2] for t in chunk)),(734,sum(t[3] for t in chunk)),(932,chunk[-1][-1])]:
            txt(x,1108,money(val),26,True,INK,'rm')
        line(1145,accent)
        txt(60,1197,'조회 종료' if page==total else '다음 쪽 이월',25,False,MUTED)
        txt(943,1197,money(chunk[-1][-1])+'원',27,True,INK,'rm')
    else:
        amount = data['신청금액']
        uses = funding(amount)
        txt(60,226,'대출 신청 내역' if page==2 else '자금 사용 계획',55,True)
        txt(60,322,name,32,True)
        txt(946,322,'신청일    '+data['신청일'],26,False,MUTED,'rm')
        line(369,INK,3)
        if page==2:
            for i,(k,v) in enumerate([('신청 구분','신규 대출'),('대출 과목','기업 운전자금'),('신청 금액',amount),
                                     ('대출 기간','실행일부터 24개월'),('상환 방식','원금 균등 분할상환'),
                                     ('자금 용도','원재료 매입 및 생산비 지급')]):
                pair(420+i*78,k,v)
            section_title(944,'상환 재원')
            txt(76,1041,'산업용 부품 공급 계약에 따른 납품대금으로',32)
            txt(76,1106,'매월 대출 원금과 이자를 상환할 예정입니다.',32)
        else:
            section_title(443,'자금 배분','단위  ·  천원')
            small_table(478,[78,316,-920],[('사용 항목','집행 예정월','신청 금액'),
               ('원재료 매입','2027년 01월',money(uses[0])),('인건비','2027년 02월',money(uses[1])),
               ('외주 가공비','2027년 03월',money(uses[2])),('합계','',money(sum(uses)))],74)
            section_title(932,'집행 증빙')
            txt(76,1022,'원재료와 외주 가공비는 세금계산서로 확인하며',31)
            txt(76,1085,'인건비는 급여대장과 이체 내역으로 확인합니다.',31)
    line(1251)
    txt(63,1311,'가상 서류   ·   증빙 효력 없음',30,color=MUTED)
    if not hidden:
        txt(944,1311,f'{page} / {total}',39,True,anchor='rm')
    return im



def render(case, company):
    sections = LENGTHS.copy()
    if case == 'mixed':
        sections.insert(1, ('application', 2))
    for i, (kind, n) in enumerate(sections):
        other = (case=='mixed' and i==1) or (case=='wrong_company' and kind=='business')
        name, number = ('가상 바다','720303') if other else company[:2]
        fields = {
            'application':[('기업번호',number),('상호',name),('대표자','가상 대표'),
                           ('신청일','2026-12-15'),('신청금액',company[2])],
            'business':[('기업번호',number),('상호',name),('대표자','가상 대표')],
            'financial':[('기업번호',number),('결산일','2025-12-31'),
                         ('매출액','45' if case=='no_unit' else '45 백만원')],
            'tax':[('발급일','2026-12-01'),('만료일','2026-12-14' if case=='expired' else '2026-12-15')],
            'account':[('기업번호',number),('예금주',name),('시작일','2026-11-01'),('종료일','2026-12-15')]
        }[kind]
        for j in range(1, n+1):
            yield draw(kind, name, fields, j, n, case=='hidden' and kind=='financial' and j==2)


def packet(case, company):
    return make_pdf(list(render(case, company)))
