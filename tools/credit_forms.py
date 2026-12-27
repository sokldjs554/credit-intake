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


def ledger(kind, page):
    bank = kind == 'account'
    header = ['거래일', '입금', '출금'] if bank else ['계정', '당기', '전기']
    yield header
    for i in range(1, 10):
        yield [f'{page}월 {i:02}일' if bank else f'항목 {i:02}',
               f'{(page*7+i)*1000:,}', f'{(page*6+i)*1000:,}']


def draw(kind, name, fields, page, total, hidden=False):
    title, letter, accent, wash, section = STYLES[kind]
    im = Image.new('RGB', (1008, 1410), 'white')
    d = ImageDraw.Draw(im)

    def txt(x, y, text, size=33, bold=False, color=INK, anchor='lm'):
        d.text((x, y), text, fill=color, font=font(size, bold), anchor=anchor)

    def line(y, fill=LINE, width=2):
        d.line((60, y, 948, y), fill, width)

    # A folded-paper mark and a different engraved wave for each type of form.
    for y in (51, 66, 81):
        d.polygon([(63,y+9),(82,y),(112,y),(93,y+9)], accent)
    txt(131, 70, '기업금융', 35, True)
    d.line((282, 55, 282, 88), LINE, 3)
    txt(307, 70, '접수 서류', 30, color=MUTED)
    d.rounded_rectangle((807,40,947,102), radius=9, fill=wash)
    txt(877, 69, '견 본', 30, True, accent, 'mm')
    line(137)
    txt(58, 227, title, 69, True)
    txt(62, 352, name, 41, color=MUTED)
    phase = (ord(letter)-65) * .68
    for i in range(11):
        points = []
        for j in range(184):
            t = j/183
            a = (i - 5)*4.8
            y = 360 + a + 23*sin(t*2*pi + phase + i*.26)
            points.append((562+j*2.1, y))
        d.line(points, accent, 2)

    table = page > 1 and kind in ('account','financial')
    if page > 1:
        section = {'account':'입출금 내역', 'financial':'계정별 내역',
                   'application':'신청 내역' if page == 2 else '자금 사용 계획'}[kind]
    txt(62, 458, f'{page:02}', 35, True, accent)
    txt(128, 458, section, 37, True)
    txt(945, 460, f'{letter}   /   {page:02}', 29, color=MUTED, anchor='rm')
    line(509, INK, 4)

    if table:
        for i, cells in enumerate(ledger(kind, page)):
            y = 513 + 68*i
            if i == 0:
                d.rectangle((60,y,948,y+66), wash)
            for j, value in enumerate(cells):
                txt((87,582,916)[j], y+32, value, 32, not i, accent if not i else INK,
                    'rm' if j else 'lm')
            line(y+67)
    else:
        if page > 1:
            fields = [('법인명', name), ('사업장','가상시 예시구'), ('업종','제조업'),
                      ('기준일','2026년 12월 14일')]
        for k, (label, value) in enumerate(fields):
            y = 516 + 126*k
            txt(82, y+57, label, 39, color='#584f47')
            # Keep the primary value column compatible with the two-pass OCR crop.
            d.text((368, y+20), value, font=font(47), fill=INK)
            line(y+119)
        if kind in ('tax','business'):
            d.rounded_rectangle((770,1032,930,1192), radius=13, outline=accent, width=4)
            d.rounded_rectangle((780,1042,920,1182), radius=6, outline=accent, width=2)
            for k, ch in enumerate('가상견본'):
                txt(819+62*(k%2), 1077+65*(k//2), ch, 51, True, accent, 'mm')
        if page > 1:
            txt(64, 1153, '문서 처리 기능을 확인하기 위한 가상 서식입니다.', 31, color=MUTED)
    line(1251)
    txt(63, 1311, '가상 서류   ·   증빙 효력 없음', 30, color=MUTED)
    if not hidden:
        txt(944, 1311, f'{page} / {total}', 39, True, anchor='rm')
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
