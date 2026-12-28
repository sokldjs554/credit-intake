"""Deterministic fictional accounts for the synthetic credit packets, in KRW thousands."""
from datetime import date, timedelta


def accounts(number):
    # Separate borrowers share the template and the recorded sales field.
    offset = int(number[-2:]) * 7
    def year(current):
        cash, receivable, stock, plant = (
            (8460, 5700, 4100, 17740) if current else (6120, 4800, 3800, 15780))
        cash += offset
        payable, short, long = (4280, 3500, 5200) if current else (3700, 3200, 5800)
        sales, cost, payroll, rent, deprec, other, interest, fees, tax = (
            (45000, 27000, 7200, 2160, 1260, 1180, 80, 480, 580)
            if current else (39600, 24700, 6400, 1980, 1000, 1020, 50, 450, 410))
        gp = sales - cost
        sga = payroll + rent + deprec + other
        op = gp - sga
        before = op + interest - fees
        income = before - tax
        capital = 10000
        retained = (7800 if current else 4110) + offset + income
        equity = capital + retained
        liquid = cash + receivable + stock
        total = liquid + plant
        debts = payable + short + long
        balance = [liquid, cash, receivable, stock, plant, plant, total,
                   payable+short, payable, short, long, debts,
                   capital, retained, equity, equity+debts]
        pnl = [sales, cost, gp, sga, payroll, rent, deprec, other, op,
               interest, fees, before, tax, income]
        opening = (6120 if current else 4800) + offset
        ar_change, stock_change, ap_change, capex = (
            (-900, -300, 580, -3220) if current else (-600, -400, 330, -2400))
        operating = income + deprec + ar_change + stock_change + ap_change
        short_change, long_change = (300, -600) if current else (200, -500)
        financing = short_change + long_change
        change = operating + capex + financing
        flow = [operating, income, deprec, ar_change, stock_change, ap_change, capex,
                capex, financing, short_change, long_change, change, opening, opening+change]
        if equity + debts != total or opening + change != cash:
            raise ValueError('unbalanced financial statements')
        return balance, pnl, flow
    return tuple(tuple(zip(row, prev, strict=True))
                 for row, prev in zip(year(True), year(False), strict=True))


LABELS = (
    ('Ⅰ. 유동자산', '현금및현금성자산', '매출채권', '재고자산', 'Ⅱ. 비유동자산',
     '유형자산', '자산총계', 'Ⅰ. 유동부채', '매입채무', '단기차입금',
     'Ⅱ. 비유동부채 · 장기차입금', '부채총계', '자본금', '이익잉여금', '자본총계', '부채와 자본총계'),
    ('Ⅰ. 매출액', 'Ⅱ. 매출원가', 'Ⅲ. 매출총이익', 'Ⅳ. 판매비와관리비',
     '급여', '지급임차료', '감가상각비', '기타 관리비', 'Ⅴ. 영업이익', '이자수익',
     '이자비용', 'Ⅵ. 법인세비용차감전순이익', '법인세비용', 'Ⅶ. 당기순이익'),
    ('Ⅰ. 영업활동 현금흐름', '당기순이익', '감가상각비', '매출채권의 증가',
     '재고자산의 증가', '매입채무의 증가', 'Ⅱ. 투자활동 현금흐름', '유형자산 취득',
     'Ⅲ. 재무활동 현금흐름', '단기차입금의 증가', '장기차입금의 상환',
     '현금및현금성자산의 순증가', '기초 현금및현금성자산', '기말 현금및현금성자산')
)
TITLES = ('재무상태표', '손익계산서', '현금흐름표')
SUBTOTALS = ({0, 4, 7, 10}, {0, 1, 3, 11}, {0, 6, 8, 11})
TOTALS = ({6, 11, 14, 15}, {2, 8, 13}, {13})


def transactions(number):
    """Return opening balance and thirty dated movements in won."""
    start = date(2026, 11, 1)
    opening = 4286000 + int(number[-2:])*3000
    balance = opening
    events = (
        ('제품대금', 1620000), ('자재구매', -632500), ('운송비', -87000),
        ('판매대금', 814000), ('관리비', -128400), ('외주비', -450000),
        ('수수료', -2200), ('납품대금', 525000), ('소모품', -79800),
        ('원재료', -360000), ('포장비', -64500), ('가공대금', 846000),
        ('통신비', -49200), ('전력비', -163400), ('반품환급', 45000),
        ('외주가공', -384000), ('예금이자', 1330), ('급여이체', -1260000),
        ('부품대금', 1623000), ('임차료', -180000), ('카드정산', 324120),
        ('세금납부', -239000), ('수수료', -1100), ('택배비', -89000),
        ('납품대금', 1195000), ('보험료', -116200), ('자재선급', -785000),
        ('부품매입', -302800), ('매출입금', 725000), ('통신비', -48900),
    )
    dates = [start+timedelta(days=i) for i in range(45) if (start+timedelta(days=i)).weekday()<5]
    rows = []
    for i, (day, (memo, value)) in enumerate(zip(dates[:29]+dates[-1:], events, strict=True)):
        if i in (0, 17, 24):
            value += (100 if value > 0 else -100)*int(number[-2:])
        balance += value
        rows.append((day, memo, max(0, -value), max(0, value), balance))
    return opening, rows


def funding(text):
    total = int(text.split()[0].replace(',', ''))
    purchases, labor = total*52//100, total*28//100
    return purchases, labor, total-purchases-labor
