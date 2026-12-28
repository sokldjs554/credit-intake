"""Local integration for supported synthetic image PDFs only. No fixture labels enter inference."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from time import perf_counter
import pypdfium2 as pdfium
import torch

from extract import application_amount as won, company_pair as company, amount_review
from models import document, title_review
from rules import intake_dates as dates, packet_review as review
from serving.split_pdf import split_pdf, render_pages
from tools.check_quant import cpu_session
from tools.recheck_packet import network, frozen, normalized, ROOT
from tools.prepare_titles import read, KOR
from tools.amount_forms import ocr
from tools.prepare_amount_review import prepare_cell

LABELS = [('기업번호','상호','대표자','신청일','신청금액'), ('기업번호','상호','대표자'),
          ('기업번호','결산일','매출액'), ('발급일','만료일'), ('기업번호','예금주','시작일','종료일')]
KINDS = review.KINDS


def _read(args):
    page, k, label, im, folder, kind = args
    y=516+126*k
    lb=[56,y+3,332,y+116]
    vb=[340,y+3,945,y+116]
    if kind is not None and kind != 4:
        from serving.print_zones import boxes, read_cell
        lb, vb = boxes(kind, k)
        raw = read_cell(im, lb, folder, label=True)
        value = read_cell(im, vb, folder)
    else:
        raw = ocr(im, lb, folder)
        value = ocr(im, vb, folder)
    row=dict(id=f'{page}-{k+1}',page=page,revision=1,label=raw,value=value,
             label_box=lb,value_box=vb,slot=label)
    if label=='신청금액':
        row['second']=prepare_cell(im,vb,folder)['second']
    return row


def inspect_fields(items, stamp):
    """Require every expected label, matching identities, dates and explicit units."""
    values = {}
    errors = []
    for doc in items:
        kind=doc['kind']
        fields={}
        for row in doc['rows']:
            if ''.join(row['label'].split())!=row['slot']:
                errors.append('label:'+row['id'])
                continue
            fields[row['slot']]=row['value']
        values[kind]=fields
    if errors:
        return errors,{}
    app,reg,fin,tax,bank=[values[k] for k in KINDS]
    rows=[r for doc in items for r in doc['rows']]
    spans={d['kind']:[d['range']['first'],d['range']['last']] for d in items}
    matched, statuses=company.compare(rows,spans[KINDS[0]],spans[KINDS[1]],1)
    if not matched:
        errors.append('company')
    number=company.normalize('기업번호',app['기업번호'])
    name=company.normalize('상호',app['상호'])
    for fields,code in [(fin,'financial_id'),(bank,'account_id')]:
        if not number or company.normalize('기업번호',fields['기업번호'])!=number:
            errors.append(code)
    if not name or name!=company.normalize('상호',bank['예금주']):
        errors.append('holder')
    amount,ids,reason=won.select_amount(rows,spans[KINDS[0]])
    cells=[r for r in rows if r['id'] in ids]
    amount,why=amount_review.review_amount(amount,cells,won.parse_won,use_ink=False)
    if won.field_status(amount,reason)!='ready' or why!='ready':
        errors.append('request')
    sales=won.parse_won(fin['매출액'])
    if sales is None:
        errors.append('sales')
    calendar=dict(applied=app['신청일'],closed=fin['결산일'],issued=tax['발급일'],
                  expires=tax['만료일'],start=bank['시작일'],end=bank['종료일'])
    errors+=dates.date_issues(calendar,stamp)
    return errors,dict(name=name,number=number,company_checks=statuses,amount=amount,
                       amount_check=why,sales=sales,calendar=calendar)


def validate(docs, total, key, stamp, method):
    selected=[]
    for d in docs:
        index=d[method]['joint']
        selected.append(dict(kind=KINDS[index] if index>=0 else 'unknown',range=d['range'],
                             disposition='included',rows=d['rows']))
    errors=[]
    fields={}
    # No implicit choice between two applications and no stale data after an early exit.
    if not review.document_issues(selected) and review.covers_pages(selected,total):
        errors,fields=inspect_fields(selected,stamp)
    check=dict(packet_id=key,revision=1,issues=errors)
    state,issues=review.review(selected,total,key,1,check)
    if state=='ready' and not fields:
        raise ValueError('empty accepted record')
    return dict(packet_id=key,revision=1,state=state,issues=issues,fields=fields)


def payload(result):
    r=result['adapted']
    if r['state']!='ready' or r['issues']:
        raise ValueError('registration blocked')
    f=r['fields']
    def day(k):
        return dates.parse_day(f['calendar'][k]).isoformat()
    record=dict(case_id=r['packet_id'],revision=1,submission_ref='synthetic-'+result['sha256'][:24],
                entity_ref='mock-'+f['number'],company_name=f['name'],requested_krw=str(f['amount']),
                application_date=day('applied'),fiscal_period_end=day('closed'),
                tax_valid_until=day('expires'),statement_end=day('end'),
                source_document_ids=[d['id'] for d in result['docs']])
    from tools.check_registration import wire
    return dict(record,payload_sha256=sha256(wire(record)).hexdigest())


class Pipeline:
    def __init__(self, cache, folder, heads):
        torch.set_num_threads(1)
        self.folder=folder
        if sha256((folder/'kor.traineddata').read_bytes()).hexdigest()!=KOR:
            raise ValueError('Korean OCR weights differ')
        graph=cache/'packet11-int8.onnx'
        expected=json.loads((ROOT/'records/11/split.json').read_text())['model_sha256']
        if sha256(graph.read_bytes()).hexdigest()!=expected:
            raise ValueError('unexpected stage 11 graph')
        self.session=cpu_session(graph)
        self.encoder,_=network(cache,frozen()[0])
        self.heads={}
        for method,state in json.loads(heads.read_text()).items():
            head=document.DocumentHead()
            head.load_state_dict({k:torch.tensor(v) for k,v in state.items()})
            self.heads[method]=head.eval()

    def analyze(self, data, received_at, *, print_layout=False):
        start=perf_counter()
        key=sha256(data).hexdigest()
        out=dict(sha256=key,received_at=received_at.isoformat(),docs=[])
        split,parts=split_pdf(data,self.session)
        out['split']=split
        out['timing_ms']={'split':round((perf_counter()-start)*1000,2)}
        if not parts:
            for method in self.heads:
                out[method]=dict(packet_id=key[:16],revision=1,state='needs_review',issues=['footer'],fields={})
            out['timing_ms']['analysis']=out['timing_ms']['split']
            return out,[]
        jobs=[]
        with closing(pdfium.PdfDocument(data)) as pdf:
            for (a,b),part in zip(split['spans'],parts,strict=True):
                _,ims=render_pages(part)
                with torch.inference_mode():
                    features=self.encoder(normalized(ims,range(len(ims))))
                texts=[read(ims[0],s,self.folder)['text'] for s in (2,3)]
                doc=dict(id=f'{key[:16]}-{a}-{b}',range=dict(first=a,last=b),titles=texts,rows=[])
                for method,head in self.heads.items():
                    with torch.inference_mode():
                        z=head(features,[(1,len(ims))])
                        probs=z.softmax(1)[0].tolist()
                    joint,reason=title_review.review(probs,texts)
                    doc[method]=dict(joint=joint,model=document.decide(z,.8)[0],reason=reason,probability=probs)
                out['docs'].append(doc)
                title,_=title_review.title_vote(texts)
                if title<0:
                    continue
                with closing(pdf[a-1]) as page, closing(page.render(scale=3)) as bitmap:
                    image=bitmap.to_pil().convert('RGB').copy()
                jobs.extend((a,i,label,image,self.folder,title if print_layout else None) for i,label in enumerate(LABELS[title]))
        lookup={d['range']['first']:d for d in out['docs']}
        with ThreadPoolExecutor(max_workers=4) as pool:
            for row in pool.map(_read,jobs):
                lookup[row['page']]['rows'].append(row)
        for method in self.heads:
            out[method]=validate(out['docs'],len(split['raw']),key[:16],received_at,method)
        out['timing_ms']['analysis']=round((perf_counter()-start)*1000,2)
        return out,parts
