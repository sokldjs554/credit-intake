"""Freeze expected cases before inference. Only synthetic documents can reach the mock ledger."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import statistics
import tempfile
from time import perf_counter

from serving.intake import Pipeline,payload,ROOT,KINDS
from serving.dispatch import dispatch
from tools.check_registration import wire
from tools.intake_samples import TRAIN,DEV,TEST,CASES,sample
from tools.registration_trial import Receiver

DIR=ROOT/'records/21'
STAMP=datetime.fromisoformat('2026-12-14T15:00:00+00:00')
REASONS={'normal':[], 'mixed':['duplicate:application'],'expired':['field:tax'],
         'wrong_company':['field:company'],'no_unit':['field:sales'],'hidden':['footer']}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def freeze():
    paths=['serving/intake.py','tools/intake_samples.py','tools/intake_trial.py',
           'tools/adapt_intake.py','records/21/heads.json','records/21/training.json',
           'models/document.py','models/title_review.py','serving/split_pdf.py',
           'rules/registration.py','rules/packet_review.py','rules/intake_dates.py',
           'extract/application_amount.py','extract/amount_review.py','extract/company_pair.py']
    spec=dict(files={k:digest(ROOT/k) for k in paths},cases=[])
    assert not {v[1] for v in TRAIN+[DEV]} & {v[1] for v in TEST}
    assert len(set(v[1] for v in TEST))==len(TEST)
    for i,(case,company) in enumerate(zip(CASES+('normal','normal'),TEST,strict=True)):
        pdf=sample(case,company,1)
        lengths=[3,1,4,1,4]
        types=list(range(5))
        if case=='mixed':
            lengths.insert(1,2)
            types.insert(1,0)
        spans=[[sum(lengths[:j])+1,sum(lengths[:j+1])] for j in range(len(lengths))]
        spec['cases'].append(dict(key=f'H{i+1:02}',case=case,sha256=sha256(pdf).hexdigest(),
            spans=spans,types=types,expected=REASONS[case],number=company[1],name=company[0].replace(' ',''),
            amount=int(company[2].split(',')[0])*1000000))
    target=DIR/'manifest.json'
    with target.open('x') as stream:
        json.dump(spec,stream,ensure_ascii=False,indent=2)
        stream.write('\n')


def send_mock(result):
    r=result['adapted']
    if r['state']!='ready':
        return dict(action='blocked',posts=0,gets=0,rows=0,trace=[])
    p=payload(result)
    with tempfile.TemporaryDirectory() as tmp:
        server=Receiver(tmp,p)
        try:
            server.start('drop')
            trace=dispatch(r,wire(p),'sample-'+result['sha256'],server.call,wait=lambda _:None)
            trace['rows']=server.count()
            return trace
        finally:
            server.stop()


def grade(spec,out,method):
    r=out[method]
    truth={tuple(s):k for s,k in zip(spec['spans'],spec['types'])}
    counts={'correct':0,'wrong':0,'held':0,'broken':0,'extra':0}
    found={}
    for d in out['docs']:
        found[d['range']['first'],d['range']['last']]=d[method]['joint']
    for span,k in truth.items():
        pred=found.get(span)
        key='broken' if pred is None else 'held' if pred==-1 else 'correct' if pred==k else 'wrong'
        counts[key]+=1
    counts['extra']=len(set(found)-set(truth))
    exact_fields=all(r['fields'].get(k)==spec[k] for k in ('amount','name','number'))
    exact_fields &= r['fields'].get('sales')==45000000 and r['fields'].get('calendar')==dict(
        applied='2026-12-15',closed='2025-12-31',issued='2026-12-01',expires='2026-12-15',
        start='2026-11-01',end='2026-12-15')
    ready=r['state']=='ready'
    valid=not spec['expected']
    counts.update(correct_ready=int(ready and valid and exact_fields),
                  unsafe=int(ready and (not valid or not exact_fields)),
                  false_hold=int(not ready and valid),correct_hold=int(not ready and not valid),
                  reason_exact=int(spec['expected']==r['issues']))
    return counts


def run(cache,folder,dest):
    spec=json.loads((DIR/'manifest.json').read_text())
    for file,h in spec['files'].items():
        if digest(ROOT/file)!=h:
            raise ValueError(file+' changed')
    pipe=Pipeline(cache,folder,DIR/'heads.json')
    dest.mkdir(parents=True,exist_ok=False)
    records=[]
    for case,company in zip(spec['cases'],TEST,strict=True):
        pdf=sample(case['case'],company,1)
        if sha256(pdf).hexdigest()!=case['sha256']:
            raise ValueError('different PDF rendering')
        path=dest/case['key']
        path.mkdir()
        (path/'input.pdf').write_bytes(pdf)
        runs=[]
        for iteration in range(2):
            start=perf_counter()
            result,parts=pipe.analyze(pdf,STAMP)
            result['http']=send_mock(result)
            elapsed=round((perf_counter()-start)*1000,2)
            runs.append(dict(**result.pop('timing_ms'),through_mock=elapsed))
            if not iteration:
                first=result
                for j,part in enumerate(parts,1):
                    (path/f'doc-{j}.pdf').write_bytes(part)
            elif first!=result:
                raise RuntimeError(f"unstable output {case['key']}")
        score={m:grade(case,result,m) for m in ('baseline','adapted')}
        records.append(dict(key=case['key'],result=result,score=score,times=runs))
        print(case['key'],case['case'],result['adapted']['issues'],result['http']['action'],runs,flush=True)
    summary={m:{k:sum(row['score'][m][k] for row in records) for k in records[0]['score'][m]}
             for m in ('baseline','adapted')}
    summary['median_ms']={k:statistics.median(t[k] for row in records for t in row['times'])
                          for k in records[0]['times'][0]}
    report=dict(synthetic=True,manifest=digest(DIR/'manifest.json'),summary=summary,records=records)
    (dest/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(summary,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--freeze',action='store_true')
    parser.add_argument('paths',nargs='*',type=Path)
    args=parser.parse_args()
    if args.freeze:
        freeze()
    elif len(args.paths)==3:
        run(*args.paths)
    else:
        parser.error('model_cache korean_tessdata new_output_directory')
