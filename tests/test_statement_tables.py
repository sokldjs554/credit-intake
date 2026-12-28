"""Tests for the printable synthetic statements and the independent readback."""
import json
from datetime import date, time, datetime
from pathlib import Path

import pytest

from tools.statement_data import accounts, funding, transactions, posting
from serving.statement_reader import parse_amount, read_tables

OUT=Path(__file__).resolve().parents[1]/'records'
SPECS=[c for sub in ('21', '21/number') for c in json.loads((OUT/sub/'manifest.json').read_text())['cases']
       if c['key'] in json.loads((OUT/'ui-128/index.json').read_text())]


def audit(spec):
    packet=json.loads((OUT/'ui-128'/(spec['key']+'.json')).read_text())
    if spec['key']=='H06':
        assert packet['ledger']=={}
        return {}
    totals={}
    for page, tab in packet['ledger'].items():
        idx=tab['offset']-1
        if tab['kind']==2:
            expected=accounts(spec['number'])[idx]
        else:
            rows=transactions(spec['number'])[1][idx*10:idx*10+10]
            expected=[r[2:] for r in rows]
        for cells, values in zip(tab['rows'],expected,strict=True):
            for c,v in zip(cells,values,strict=True):
                left,top,right,bottom=c['box']
                assert 0<=left<right<=1008 and 0<=top<bottom<=1410
                status=('dash' if c['dash'] and not v else 'hold' if c['value'] is None and not c['dash']
                        else 'correct' if c['value']==v else 'wrong')
                name=('bank' if tab['kind']==4 else 'financial')+'_'+status
                totals[name]=totals.get(name,0)+1
    return totals


@pytest.mark.parametrize('spec',SPECS,ids=lambda s:s['key'])
def test_balances_and_dates(spec):
    number=spec['number']
    bs,pl,cf=accounts(number)
    for i in range(2):
        b,p,c=([x[i] for x in section] for section in (bs,pl,cf))
        assert b[6]==b[11]+b[14]==b[-1]
        assert p[0]-p[1]-sum(p[4:8])==p[8]
        assert p[-1]==p[8]+p[9]-p[10]-p[12]==c[1]
        assert sum(c[1:6])==c[0]
        assert c[0]+c[6]+c[8]+c[12]==c[-1]==b[1]
    assert cf[12][0]==cf[13][1]
    assert bs[13][0]-bs[13][1]==pl[13][0]
    assert bs[5][1]-cf[7][0]-pl[6][0]==bs[5][0]
    assert sum(funding(f"{spec['amount']//1000:,} 천원"))*1000==spec['amount']
    balance, rows=transactions(number)
    assert len(rows)==30
    assert len(set(r[0] for r in rows)) < len(rows)
    stamps=[]
    for i,(day,memo,out,deposit,end) in enumerate(rows):
        clock,channel = posting(i,memo,deposit)
        assert channel and memo
        stamps.append(datetime.combine(day,time.fromisoformat(clock)))
        assert datetime(2026,11,1)<=stamps[-1]<=datetime(2026,12,14,18)
        assert stamps == sorted(set(stamps))
        assert bool(out)!=bool(deposit)
        assert balance+deposit-out==end
        balance=end


@pytest.mark.parametrize('spec',SPECS,ids=lambda s:s['key'])
def test_rendered_columns(spec):
    result=audit(spec)
    if spec['key']!='H06':
        assert result=={'financial_correct':88,'bank_correct':60,'bank_dash':30}


def test_damaged_or_ambiguous_amounts():
    assert parse_amount('(12,000)')==-12000 and parse_amount('0')==0
    for value in ['(12', '5,2', '–', '', '1O0', '(500', '12 34']:
        assert parse_amount(value) is None
    with pytest.raises(ValueError,match='different PDF'):
        read_tables(b'changed',{'sha256':'no match'})


@pytest.mark.parametrize('spec', [s for s in SPECS if s['key']!='H06'], ids=lambda s:s['key'])
def test_readback_chain(spec):
    packet = json.loads((OUT/'ui-128'/(spec['key']+'.json')).read_text())
    docs = packet['docs']
    bank = [t for t in packet['ledger'].values() if t['kind']==4]
    assert [t['offset'] for t in bank]==[1,2,3]
    balance, expected = transactions(spec['number'])
    for sheet in bank:
        assert sheet['opening']['value']==balance
        for debit,credit,end in sheet['rows']:
            assert debit['dash'] != credit['dash']
            balance += credit['value'] if debit['dash'] else -debit['value']
            assert balance==end['value']
    assert balance==expected[-1][-1]
    fields = lambda doc:{r['slot']:r['value'] for r in doc['rows']}
    assert fields(docs[-1])['예금주']==fields(docs[0])['상호']
    assert fields(docs[-1])['종료일'] < fields(docs[0])['신청일']
    issue,expiry = [date.fromisoformat(fields(docs[-2])[k]) for k in ('발급일','만료일')]
    assert (expiry-issue).days==30
    from tools.credit_forms import SIGNERS
    for doc in docs:
        row=fields(doc)
        if '대표자' in row:
            assert row['대표자']==SIGNERS[row['상호'].split()[-1]]
