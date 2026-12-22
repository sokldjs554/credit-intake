"""Synthetic-only intake. All decisions use the exact logit calls made on the PDF crops."""
from collections import Counter, deque
from pathlib import Path
from time import perf_counter
import tempfile
import json
import sys

from run import base, torch, st, c
from compare43 import accept, mapped, stats, KINDS


def attach(kit):
    # The 33 numeric code provides serving.form_rotation. The 42 kit adds PDF modules.
    import serving
    serving.__path__.insert(0,str(kit/'serving'))
    sys.path.insert(0,str(kit))
    import paired
    c.require(paired.ASSETS==kit/'pdf42','PDF 키트 경로 불일치')
    return paired


class Capture:
    def __init__(self,net):
        self.net=net
        self.logits=deque()

    def __call__(self,x):
        z=self.net.forward(x)
        self.logits.append(torch.from_numpy(z[0]))
        return z

    def prediction(self,evidence):
        reads=[]
        for text in evidence['views']:
            logits=self.logits.popleft()
            prob,ids=logits.softmax(-1).max(-1)
            decoded=base.eng.collapse(ids.tolist(),prob.tolist())[0]
            c.require(decoded==text,'PDF 디코딩 불일치')
            score=min(1.,st.ocr.sequence_score(logits,text)) if text else 0.
            reads.append((text,score))
        if not reads:
            return None
        pred=st.ocr.voted(reads,'fixed_after_two' if len(reads)==2 else 'three')
        c.require(pred.text==evidence['candidate'],'PDF 판독값 불일치')
        return pred


def apply_gate(result,reader,rule):
    before=Counter()
    gated=0
    for doc in result['docs']:
        for row in doc['rows']:
            e=row.get('crosscheck')
            if not e:
                continue
            before[e['status']]+=1
            pred=reader.prediction(e)
            if e['status']!='agree':
                continue
            c.require(pred is not None,'기업번호 근거 누락')
            q=base.risk40.confidence(rule['old'],pred)
            if not accept(mapped(rule['weights'],q),st.ocr.valid(pred.text),rule['cut']):
                gated+=1
                e['status']='confidence_hold'
                row['value']=''
                decision=result['adapted']
                decision['issues'].append('confidence:'+row['id'])
                decision.update(state='needs_review',fields={})
    c.require(not reader.logits,'PDF 호출 수 불일치')
    return before,gated


def case(p,data,spec,ctx,net,rule,kind):
    start=perf_counter()
    reader=Capture(net)
    result=p.analyze(data,*ctx,(reader,'43 '+kind))
    initial=result['adapted']['state']
    before,gated=apply_gate(result,reader,rule)
    analysis_ms=(perf_counter()-start)*1000
    docs=result['docs']
    key=spec['key']
    quarantined=False
    if key=='H02' and 'duplicate:application' in result['adapted']['issues']:
        try:
            p.server.validate_quarantine(result,4,'모의 검수 · 타사 신청서')
            quarantined=True
        except ValueError:
            pass
    d=result['adapted']
    split=[list(v) for v in result['split']['spans']]==spec['spans']
    roles=[v['adapted']['joint'] for v in docs]==spec['types']
    ready=d['state']=='ready'
    exact=all(d['fields'].get(k)==spec[k] for k in ('number','name','amount')) if ready else None
    record=dict(key=key,result=result)
    passed=False
    writes=0
    if ready:
        if (key in ('H07','H02') and exact and split and roles and before['agree']>=4
                and quarantined==(key=='H02') and (key!='H02' or initial=='needs_review')):
            writes=p.server.register(record)['rows']
            passed=writes==1 and p.server.register(record)['rows']==1
    else:
        try:
            p.server.register(record)
        except ValueError:
            passed=split and ((key=='H06' and 'footer' in d['issues']) or
                (key=='N05' and roles and any(k!='agree' for k in before)
                 and any(v.startswith('numeric:') for v in d['issues'])))
        else:
            raise RuntimeError('held registration')
    return dict(key=key,initial=initial,after=d['state'],quarantined=quarantined,
                split_match=split,classes_match=roles,before_gate=before,confidence_held=gated,
                issues=d['issues'],fields_match=exact,rows=writes,passed=passed,analysis_ms=analysis_ms,
                total_ms=(perf_counter()-start)*1000)


def run(kit,nets,rule):
    import tesserocr
    p=attach(kit)
    cases=json.loads((p.ASSETS/'cases.json').read_bytes())
    head=p.document.DocumentHead()
    weights=json.loads((p.ASSETS/'heads.json').read_bytes())['adapted']
    head.load_state_dict({k:torch.tensor(v) for k,v in weights.items()})
    ctx=((p.session(False),p.session(True)),head.eval())
    output=dict(synthetic_only=True,receiver='loopback',tesseract=tesserocr.tesseract_version().splitlines()[0])
    rows={k:[] for k in KINDS}
    with torch.no_grad():
        for i in range(2):
            for j,key in enumerate(p.NAMES):
                spec=cases[key]
                data=p.read_bytes(key+'.pdf',spec['sha256'])
                rotate=(i+j)%3
                for k in KINDS[rotate:]+KINDS[:rotate]:
                    with tempfile.TemporaryDirectory() as tmp:
                        p.server.LEDGER=Path(tmp)
                        v=case(p,data,spec,ctx,nets[k],rule,k)
                    rows[k].append(dict(repeat=i+1,**v))
                    print('PDF',i+1,key,k,v['after'],'기대 결과',v['passed'],flush=True)
    for k,values in rows.items():
        output[k]=dict(rows=values,passed=sum(int(v['passed']) for v in values),
            total_ms=stats([v['total_ms'] for v in values]),analysis_ms=stats([v['analysis_ms'] for v in values]))
    return output
