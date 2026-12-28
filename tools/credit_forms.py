"""Original, non-issuable print layouts for the seven synthetic review packets."""
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from serving.print_zones import CENTERS, boxes
from tools.demo_split import make_pdf
from tools.intake_samples import LENGTHS
from tools.sample_forms import font
from tools.statement_data import accounts, funding, transactions, posting, LABELS, TITLES, SUBTOTALS, TOTALS


INK = '#241f1b'
MUTED = '#635d57'
BANK = '#a63819'
RED = '#963848'
BRONZE = '#825316'
VIOLET = '#58447a'
TITLE = ('기업 여신 신청서', '사업자등록증', '재무제표', '납세증명서', '거래내역서')


def money(n):
    return f'({-n:,})' if n < 0 else f'{n:,}'


@lru_cache
def serif(n):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc', n, index=1)


class Page:
    def __init__(self):
        self.image = Image.new('RGB', (1008, 1410), 'white')
        self.d = ImageDraw.Draw(self.image)

    def text(self, x, y, s, n=28, bold=False, color=INK, anchor='lm', book=False):
        self.d.text((x, y), s, font=serif(n) if book else font(n, bold), fill=color, anchor=anchor)

    def rule(self, y, color=INK, width=2, a=60, b=948):
        self.d.line((a, y, b, y), color, width)

    def formrow(self, top, height, cuts, cells, shaded=(), size=26, tint='#fff3eb', edge='#938379'):
        for i, (left, right, s) in enumerate(zip(cuts[:-1], cuts[1:], cells, strict=True)):
            self.d.rectangle((left, top, right, top+height), fill=tint if i in shaded else 'white',
                             outline=edge, width=1)
            self.text((left+right)//2, top+height//2, s, size, i in shaded, anchor='mm')

    def check(self, x, y, s, checked, color):
        self.d.rectangle((x, y-11, x+22, y+11), outline=color, width=2)
        if checked:
            self.d.line((x+4,y-2,x+10,y+6,x+23,y-12), color, 4)
        self.text(x+34, y, s, 25, checked)

    def fields(self, kind, fields):
        for i, (key, val) in enumerate(fields):
            lb, vb = boxes(kind, i)
            y = CENTERS[kind][i]
            self.text(lb[0]+(12 if kind == 0 else 26), y, key, 39, color='#584f47')
            self.d.text((vb[0]+28, y-37), val, font=font(47), fill=INK)

    def finish(self, page, total, hidden=False):
        self.text(66, 1311, '가상 서류   ·   증빙 효력 없음', 28, color=MUTED)
        if not hidden:
            self.text(944, 1311, f'{page} / {total}', 39, True, anchor='rm')
        return self.image


def application(p, name, fields, page):
    t, line, row = p.text, p.rule, p.formrow
    values = dict(fields)
    t(60, 65, '기업금융센터', 33, True, BANK)
    t(60, 114, '여신 상담용   /   견본', 24, color=MUTED)
    row(35, 43, (600,716,832,948), ('담당','검토','결재'), (0,1,2), 23)
    row(78, 62, (600,716,832,948), ('', '', ''))
    t(60, 226, [TITLE[0], '여신 조건 및 상환 계획', '자금 사용 계획서'][page-1], 64, True)
    line(303, BANK, 5)
    if page == 1:
        t(61, 348, '01   신청인 현황', 32, True, BANK)
        t(945, 350, '기업번호는 접수처 대조용입니다', 23, color=MUTED, anchor='rm')
        for i, (k, v) in enumerate([('유형','법인'),('업종','제조업'),('업력','8년'),
                                    ('구분','신규'),('기간','24개월')]):
            y = CENTERS[0][i]-44
            row(y, 88, (60,273,675,785,948), ('','',k,v), (0,2))
        t(60, 716, '02   여신 신청 내용', 32, True, BANK)
        p.check(470, 720, '운전자금', True, BANK)
        p.check(704, 720, '시설자금', False, BANK)
        p.fields(0, fields)
        row(949, 69, (60,273,948), ('상환 방법', '매월 원금 균등 분할상환'), (0,))
        row(1018, 69, (60,273,948), ('담보 구분', ''), (0,))
        for i, s in enumerate(('신용', '보증서', '부동산')):
            p.check(315+i*200, 1053, s, i == 1, BANK)
        t(60, 1130, '위 내용으로 기업 운전자금 대출을 신청합니다.', 28)
    else:
        t(60, 361, name, 34, True)
        t(946, 361, '신청일   '+values['신청일'], 26, color=MUTED, anchor='rm')
        if page == 2:
            t(60,445,'03   희망 거래 조건',32,True,BANK)
            for i, cells in enumerate([('여신 과목','기업 운전자금','거래 방식','건별 대출'),
                                       ('신청금액',values['신청금액'],'여신 기간','24개월'),
                                       ('원금 상환','원금 균등','이자 납입','매월 후취'),
                                       ('거치 기간','없음','금리 유형','변동금리')]):
                row(493+83*i,83,(60,235,527,704,948),cells,(0,2))
            t(60,905,'04   상환 재원 및 지급 방법',32,True,BANK)
            row(961,76,(60,273,948),('상환 재원','산업용 부품 공급 계약에 따른 매출대금'),(0,))
            row(1037,76,(60,273,948),('입금 계좌','기업 보통예금    ••••  '+values['기업번호'][-4:]),(0,))
            t(60,1156,'대출 조건은 상담을 위한 희망 사항입니다.',25,color=MUTED)
        else:
            t(60,446,'05   자금 집행 예정표',32,True,BANK)
            t(946,446,'단위  천원',25,color=MUTED,anchor='rm')
            cols = (60,310,522,716,948)
            uses = funding(values['신청금액'])
            row(495,64,cols,('사용 항목','집행 예정월','금액','증빙 자료'),range(4))
            for i,(item, proof) in enumerate([('원재료 매입','세금계산서'),('인건비','급여대장'),('외주 가공비','세금계산서')]):
                row(559+i*83,83,cols,(item,f'2027년 {i+1}월',money(uses[i]),proof))
            row(808,74,cols,('합계','',money(sum(uses)),''),range(4))
            t(60,967,'06   필요 사유',32,True,BANK)
            line(1014)
            t(70,1062,'신규 발주분 생산에 필요한 소재를 먼저 확보하고',29)
            t(70,1120,'납품대금 회수 전까지의 인건비와 외주비를 지급합니다.',29)
    t(942,1203,'신청인    '+name+'      대표자    '+values['대표자']+'      (서명 생략)',26,True,anchor='rm')
    line(1251,BANK,3)


def business(p, name, fields):
    t, line, d = p.text, p.rule, p.d
    # Decorative frame, no official seal, emblem or verification code.
    for margin, color, weight in ((28,VIOLET,3),(37,'#c5b9d6',1),(43,'#c5b9d6',1)):
        d.rectangle((margin,margin,1008-margin,1410-margin), outline=color,width=weight)
    for x,y in ((43,43),(965,43),(43,1367),(965,1367)):
        d.polygon((x-15,y,x,y-15,x+15,y,x,y+15),VIOLET)
    t(86,101,'법인사업자  ·  본점',27,True,VIOLET)
    t(921,101,'견   본',30,True,VIOLET,'rm')
    t(504,223,TITLE[1],76,True,INK,'mm',True)
    t(504,330,'등록번호    XXX - XX - XXXXX',30,True,VIOLET,'mm')
    p.fields(1,fields)
    for i, (k,v) in enumerate([('개업 연월일','2018년  1월  2일'),('법인등록번호','XXXXXX - XXXXXXX'),
                                ('사업장 소재지','가상시 예시구 산업로 12'),('본점 소재지','가상시 예시구 산업로 12')]):
        t(104,583+i*62,k,29,True)
        t(368,583+i*62,v,30)
    line(816,VIOLET,2,94,914)
    t(106,862,'사업의 종류',29,True)
    t(368,862,'업태   제조업',27)
    t(610,862,'종목   산업용 부품',27)
    line(905,VIOLET,2,94,914)
    t(106,953,'사업자 단위 과세 적용 여부',26)
    p.check(596,953,'여',False,VIOLET)
    p.check(735,953,'부',True,VIOLET)
    t(504,1024,'2026년  12월  1일     ·     가상 발급 견본',29,True,VIOLET,'mm',True)
    line(1084,'#bdb0d4',2,78,930)
    t(733,1162,'접수처 대조용',27,True,VIOLET,'mm')
    line(1239,'#bdb0d4',2,78,930)


def tax(p, name, fields):
    t, line, row = p.text, p.rule, p.formrow
    t(60,77,'국세 증명   /   금융기관 제출용 견본',25,True,RED)
    t(946,77,'발급번호   미부여',24,color=MUTED,anchor='rm')
    line(130,INK,3)
    t(504,221,TITLE[3],71,True,INK,'mm')
    tint='#f7ebed'
    for i, cells in enumerate([('상호',name,'등록번호','XXX-XX-XXXXX'),
                              ('사업장','가상시 예시구 산업로 12'),
                              ('사용 목적','')]):
        row(322+i*85,85,(60,252,509,675,948) if not i else (60,252,948),cells,
            (0,2) if not i else (0,),26,tint)
    p.check(291,534,'대금 수령',False,RED)
    p.check(493,534,'해외 이주',False,RED)
    p.check(689,534,'기타  (여신 심사)',True,RED)
    row(577,92,(60,336,948),('',''),(0,),tint=tint)
    t(60,722,'연장·유예 및 물적납세의무 관련 내역',28,True)
    t(946,722,'단위  원',22,color=MUTED,anchor='rm')
    cuts=(60,310,494,637,799,948)
    row(763,58,cuts,('구분','과세기간','세목','납부기한','세액'),range(5),24,tint)
    for i,s in enumerate(('연장·유예','물적납세의무')):
        row(821+62*i,62,cuts,(s,'해당 없음','–','–','–'),(0,),24,tint)
    t(60,984,'발급일 기준으로 위 내역 외에 체납액이 없습니다.',27)
    row(1019,92,(60,336,948),('',''),(0,),tint=tint)
    p.fields(3,fields)
    t(60,1166,'담당 부서   증명 민원실',25,color=MUTED)
    t(946,1166,'모의 발급    /    직인 생략',29,True,RED,'rm')
    t(60,1216,'이 증명서는 기재된 용도에 한하여 사용할 수 있습니다.',22,color=MUTED)
    line(1251,INK,3)



# General corporation balance sheet account codes, form 3-2(1), 2021-10-28.
BS_CODES = (1, 3, 9, 44, 80, 110, 228, 229, 230, 234, 284, 333, 334, 372, 382, 383)


def financial(p, name, fields, page):
    t, line = p.text, p.rule
    t(60,82,'제 8 기    /    결산 부속서류',27,True,BRONZE)
    t(946,82,f'일반법인용     ·     견본      {page:02}',24,color=MUTED,anchor='rm')
    line(128,BRONZE,3)
    line(136,BRONZE,1)
    bs, pnl, flow = accounts(dict(fields)['기업번호'])
    if page == 1:
        t(504,221,TITLE[2],71,True,INK,'mm')
        t(61,318,name,29,True)
        t(946,318,'2025년 1월 1일  —  2025년 12월 31일',24,color=MUTED,anchor='rm')
        for i in range(4):
            line(356+88*i,INK if i in (0,3) else '#dcd4c9',2)
        p.fields(2,fields)
        t(60,695,'결산 명세',35,True,book=True)
        t(946,695,'표 단위    천원',25,color=MUTED,anchor='rm')
        line(738)
        for i,cells in enumerate([('구분','제 8 기','제 7 기','참조'),
                                  ('자산총계',*map(money,bs[6]),'재무상태표'),
                                  ('당기순이익',*map(money,pnl[-1]),'손익계산서'),
                                  ('기말 현금',*map(money,flow[-1]),'현금흐름표')]):
            for x,s in zip((80,-491,-686,-928),cells,strict=True):
                t(abs(x),771+i*64,s,26,not i,BRONZE if not i else INK,'rm' if x<0 else 'lm')
            line(802+i*64,INK if i in (0,3) else '#dcd4c9',1)
        t(60,1063,'이익잉여금 변동',29,True,book=True)
        t(62,1131,f'전기 말 {money(bs[13][1])}   +   당기순이익 {money(pnl[-1][0])}   =   당기 말 {money(bs[13][0])}',29)
        t(62,1203,'당기 중 배당 및 기타 자본 변동 내역 없음',23,color=MUTED)
        line(1251,BRONZE,2)
        return
    idx = page - 2
    t(504,218,TITLES[idx],56,True,INK,'mm',True)
    for i, year in enumerate((2025,2024)):
        period = '12월 31일 현재' if not idx else '1월 1일부터 12월 31일까지'
        t(504,292+i*43,f'제 {8-i} 기   {year}년 {period}',26,anchor='mm')
    t(60,401,'회사명   '+name,25,True)
    t(946,401,'단위   천원',24,anchor='rm')
    line(442,INK,3)
    t(211 if idx==0 else 254,470,'계 정 과 목',24,True,anchor='mm')
    if not idx:
        t(402,470,'코드',22,True,anchor='mm')
    for x,s in [(580,'제 8 기  (당기)'),(823,'제 7 기  (전기)')]:
        t(x,470,s,24,True,anchor='mm')
    line(498)
    step = 45 if not idx else 51
    for i, (label, amounts) in enumerate(zip(LABELS[idx], (bs,pnl,flow)[idx], strict=True)):
        major = i in TOTALS[idx]
        strong = major or i in SUBTOTALS[idx]
        y = 499+i*step
        if major:
            p.d.rectangle((60,y,948,y+step-2),fill='#fff7df')
        elif strong:
            p.d.rectangle((60,y,948,y+step-2),fill='#faf8f3')
        if not idx:
            t(402,y+step//2,str(BS_CODES[i]),22,False,MUTED,'mm')
        t(74 if strong else 104,y+step//2,label,25,strong)
        for col,num in zip([680,927],amounts,strict=True):
            t(col,y+step//2,money(num),26,strong,'#a76a14' if major else INK,'rm')
        line(y+step-1, '#ded8d0', 1)
    for x in ([351,452,700] if not idx else [452,700]):
        p.d.line((x,445,x,y+step-1),'#b8aa94',1)
    line(y+step,INK,2)
    if not idx:
        t(60,1253,'주 1.  비유동부채 전액은 장기차입금입니다.',21,color=MUTED)


def account(p, name, fields, page, total):
    d, t, line = p.d, p.text, p.rule
    accent, tint, edge = '#235bb6', '#edf5ff', '#bdcde1'
    values = dict(fields)
    number = values['기업번호']
    account_no = '***-******-' + number[-4:]
    opening, rows = transactions(number)

    def band(top, bottom):
        d.rectangle((60, top, 948, bottom), fill=tint)

    def grid(xs, top, bottom):
        for x in xs:
            d.line((x, top, x, bottom), edge, 1)

    # Fictional corporate banking printout. No bank branding or validation marks.
    for i in range(3):
        x = 60 + i*16
        d.rectangle((x, 91-12*(i+1), x+10, 91), fill=accent)
    t(120, 74, '기업뱅킹', 31, True, accent)
    t(265, 75, '예금 조회    /    견본', 24, color=MUTED)
    t(948, 75, '출력일시    2026.12.14   18:00', 23, color=MUTED, anchor='rm')
    line(123, accent, 3)
    if page == 1:
        t(504, 223, TITLE[4], 69, True, anchor='mm')
        t(60, 334, '계좌번호    '+account_no, 32, True)
        t(948, 334, '기업보통예금    |    원화', 25, color=MUTED, anchor='rm')
        for i, (k, v) in enumerate([('조회 구분','입출금 전체'),('정렬 기준','과거순'),('거래 건수',f'{len(rows)}건')]):
            p.formrow(380+i*88, 88, (60,273,675,794,948), ('','',k,v), (0,2), 23, tint, edge)
        line(380, accent, 3)
        p.fields(4, fields)
        t(60, 726, '조회 기간 합계', 33, True, accent)
        t(948, 726, '단위   원', 23, color=MUTED, anchor='rm')
        band(773, 831)
        line(772, accent, 3)
        for x, s in [(84,'구분'),(430,'거래 건수'),(655,'거래 금액'),(927,'잔액')]:
            t(x, 802, s, 24, True, INK, 'lm' if x==84 else 'rm')
        for i, label in enumerate(('조회 전 잔액','출금 합계','입금 합계','최종 잔액')):
            y = 832 + 60*i
            line(y, edge, 1)
            if i == 3:
                band(y+1, y+59)
            t(84, y+30, label, 26, i==3)
            if i in (1, 2):
                amounts = [r[i+1] for r in rows if r[i+1]]
                t(430, y+30, f'{len(amounts)}건', 26, anchor='rm')
                t(655, y+30, money(sum(amounts)), 28, anchor='rm')
            else:
                t(927, y+30, money(rows[-1][-1] if i else opening), 29, True, accent, 'rm')
        grid([287, 473, 702], 772, 1072)
        line(1072, accent, 2)
        t(942, 1163, '접수처 대조용', 24, color=MUTED, anchor='rm')
    else:
        start = (page-2)*10
        chunk = rows[start:start+10]
        begin = rows[start-1][-1] if start else opening
        t(60, 187, '입출금 거래내역', 43, True)
        t(948, 193, values['시작일'].replace('-', '.')+'  ~  '+values['종료일'].replace('-', '.'),
          26, anchor='rm')
        t(60, 250, name+'     |     기업보통예금     '+account_no, 26)
        t(946, 250, '단위   원', 22, color=MUTED, anchor='rm')
        t(60, 306, f'전체 {len(rows)}건 중   {start+1} – {start+len(chunk)}건', 23, color=MUTED)
        t(735, 306, '전 페이지 이월' if start else '조회 전 잔액', 24, True, accent, 'rm')
        t(932, 306, money(begin), 26, anchor='rm')
        band(350, 399)
        line(349, accent, 3)
        for x, s in [(130,'거래일시'),(279,'적요 / 내용'),(457,'출금액'),(650,'입금액'),(847,'거래 후 잔액')]:
            t(x, 374, s, 23, True, accent, 'mm')
        for i, (day, memo, out, credit, bal) in enumerate(chunk):
            y = 400 + i*70
            line(y, edge, 1)
            clock, channel = posting(start+i, memo, credit)
            t(130, y+20, day.strftime('%m.%d'), 25, True, anchor='mm')
            t(130, y+49, clock, 21, color=MUTED, anchor='mm')
            t(279, y+20, channel, 21, color=MUTED, anchor='mm')
            t(279, y+49, memo, 24, anchor='mm')
            for x, val in [(539,out),(734,credit),(932,bal)]:
                t(x, y+35, money(val) if val else '–', 26, False, accent if x==734 and val else INK, 'rm')
        band(1100, 1168)
        line(1100, accent)
        t(76, 1134, '페이지 합계 및 잔액', 25, True)
        for x, val in [(539,sum(r[2] for r in chunk)),(734,sum(r[3] for r in chunk)),(932,chunk[-1][-1])]:
            t(x, 1134, money(val), 26, True, INK, 'rm')
        grid([200, 358], 350, 1099)
        grid([554, 747], 350, 1168)
        line(1168, accent)
        t(60, 1210, '조회 종료' if page==total else '다음 페이지로 이월', 23, color=MUTED)
        t(945, 1210, '거래일시는 한국 표준시 기준입니다.', 22, color=MUTED, anchor='rm')
    line(1251, edge)


def draw(kind, name, fields, page, total, hidden=False):
    p = Page()
    if kind == 'application':
        application(p, name, fields, page)
    elif kind == 'business':
        business(p, name, fields)
    elif kind == 'tax':
        tax(p, name, fields)
    elif kind == 'financial':
        financial(p, name, fields, page)
    elif kind == 'account':
        account(p, name, fields, page, total)
    else:
        raise ValueError('unknown form')
    return p.finish(page, total, hidden)


# Fictional signatories used only for drawing the samples.
SIGNERS = dict(누리='이서윤', 바다='박지훈', 한빛='김민준', 기린='김서현',
               다리='이현우', 다온='장서연', 보람='이진호', 샘물='서지훈')


def render(case, company):
    sections = LENGTHS.copy()
    if case == 'mixed':
        sections.insert(1, ('application', 2))
    for i, (kind, n) in enumerate(sections):
        other = (case=='mixed' and i==1) or (case=='wrong_company' and kind=='business')
        name, number = ('가상 바다','720303') if other else company[:2]
        signer = SIGNERS.get(name.split()[-1], '한지우')
        fields = {
            'application':[('기업번호',number),('상호',name),('대표자',signer),
                           ('신청일','2026-12-15'),('신청금액',company[2])],
            'business':[('기업번호',number),('상호',name),('대표자',signer)],
            'financial':[('기업번호',number),('결산일','2025-12-31'),
                         ('매출액','45' if case=='no_unit' else '45백만원')],
            'tax':[('발급일','2026-11-11' if case=='expired' else '2026-11-24'),
                   ('만료일','2026-12-11' if case=='expired' else '2026-12-24')],
            'account':[('기업번호',number),('예금주',name),('시작일','2026-11-01'),('종료일','2026-12-14')]
        }[kind]
        for j in range(1, n+1):
            yield draw(kind, name, fields, j, n, case=='hidden' and kind=='financial' and j==2)


def packet(case, company):
    return make_pdf(list(render(case, company)))
