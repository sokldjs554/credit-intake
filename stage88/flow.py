"""Local synthetic fixture. Only the five supported form types can proceed to mock review."""
from datetime import datetime
from hashlib import sha256
import fitz
from extract.application_amount import select_amount,field_status
from rules.intake_dates import date_issues
from rules.packet_review import KINDS,review
from tools.check_registration import wire,freeze
from stage86.audit import spans
from stage86c.engine import compare

TITLES=('기업대출신청서','사업자등록증','재무제표','납세증명서','예금거래내역서')
SCHEMA=(('상호','신청금액','신청일'),('상호',),('결산일',),('발급일','만료일'),('예금주','시작일','종료일'))

def sample():
    rows=[['기업대출신청서','상호 : 가상산업','신청일 : 2026-03-10','신청금액 : 12,000,000원'],
          ['자금 사용 내역','신청금액 : 12,000,000원'],
          ['사업자등록증','상호 : 가상산업'],
          ['재무제표','결산일 : 2025-12-31'],
          ['납세증명서','발급일 : 2026-03-01','만료일 : 2026-03-31'],
          ['예금거래내역서','예금주 : 가상산업','시작일 : 2026-01-01','종료일 : 2026-03-09']]
    with fitz.open() as f:
        for lines in rows:
            p=f.new_page()
            for j,s in enumerate(lines+['가상 자료']):
                p.insert_text((80,100+62*j),s,fontname='korea',fontsize=20 if j==0 else 14)
        return f.tobytes(no_new_id=True)

def read(data):
    pages=[]
    with fitz.open(stream=data,filetype='pdf') as f:
        for p in f:
            rows=[]
            for j,b in enumerate(p.get_text('blocks',sort=True)):
                line=''.join(b[4].split())
                label,_,value=line.partition(':')
                rows.append(dict(id=f'{p.number+1}-{j+1}',page=p.number+1,box=list(b[:4]),
                                 label=label,value=value))
            if not rows:raise ValueError('text layer missing')
            pages.append(rows)
    return pages

def inspect(pages,bits,stamp):
    if len(pages)!=len(bits)+1 or any(type(a)!=int or a not in (0,1) for a in bits):
        raise ValueError('invalid page decisions')
    docs=[];issues=[];fields={}
    for left,right in spans(bits):
        rows=sum(pages[left-1:right-1],[])
        title=rows[0]['label']
        kind=KINDS[TITLES.index(title)] if title in TITLES else 'unknown'
        docs.append(dict(kind=kind,range=dict(first=left,last=right-1),disposition='included',evidence=rows))
        if kind=='unknown':continue
        if any(r['label'] in TITLES for r in rows[1:]):issues.append('nested_form')
        for key in SCHEMA[KINDS.index(kind)]:
            values=[r['value'] for r in rows if r['label']==key]
            if key=='신청금액':
                value,ids,reason=select_amount(rows,(left,right-1))
                if field_status(value,reason)!='ready':issues.append('amount_'+reason)
                else:fields['requested_krw']=str(value)
            elif len(values)!=1 or not values[0]:issues.append('missing_or_duplicate_'+key)
            else:fields[kind+'_'+key]=values[0]
    def value(i,k):return fields.get(KINDS[i]+'_'+k)
    if not value(0,'상호') or len({value(0,'상호'),value(1,'상호'),value(4,'예금주')})!=1:
        issues.append('company')
    dates=dict(applied=value(0,'신청일'),closed=value(2,'결산일'),issued=value(3,'발급일'),
               expires=value(3,'만료일'),start=value(4,'시작일'),end=value(4,'종료일'))
    issues.extend(date_issues(dates,stamp))
    key='demo88'
    state,reasons=review(docs,len(pages),key,1,dict(packet_id=key,revision=1,issues=issues))
    snap=None
    if state=='ready':
        snap=freeze(key,dict(dates,requested_krw=fields['requested_krw'],holder=value(0,'상호')))
    return dict(documents=docs,state=state,issues=reasons,snapshot=snap)

def schema_review(pages,bits):
    # Supported text templates only. A heading without a matching field cannot split a page.
    if len(bits)+1!=len(pages):raise ValueError('coverage')
    proposed=list(bits)
    changed=[]
    for j,rows in enumerate(pages[1:],2):
        name=rows[0]['label']
        if name not in TITLES or rows[0]['value'] or proposed[j-2]:continue
        expected=SCHEMA[TITLES.index(name)]
        if not any(r['label']in expected and r['value'] for r in rows[1:]):continue
        changed.append(j)
        proposed[j-2]=1
    return proposed,changed

def analyze(data,models,pool,head):
    r=compare(data,models,pool,head)
    raw=[a['split'] for a in r['safe']]
    proposals,changed=schema_review(read(data),raw)
    return dict(pdf=sha256(data).hexdigest(),raw=raw,proposals=proposals,changed=changed,
                raw_flags=[i for i,a in enumerate(r["safe"],2) if a['review']],
                review_pages=sorted(set(changed)|{i for i,a in enumerate(r['safe'],2) if a['review']}),
                automatic_registration=False)

def approve(data,report,answers,stamp):
    if report['pdf']!=sha256(data).hexdigest() or len(answers)!=len(report['proposals']):
        raise ValueError('stale or incomplete')
    # A decision for every edge is required, even when the proposed flag is absent.
    checked=inspect(read(data),answers,stamp)
    if checked['state']!='ready':raise ValueError(checked['issues'])
    proof=dict(pdf=report['pdf'],answers=answers,evidence=checked['documents'],timestamp=stamp.isoformat())
    return dict(checked,proof=sha256(wire(proof)).hexdigest())
