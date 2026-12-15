"""Paired comparison after the first integrated set exposed systematic company-ID errors."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
from serving.numeric_review import reread
from tools.intake_trial import DIR,ROOT,Pipeline,STAMP,REASONS,sample,send_mock,grade,digest

EXTRA=DIR/'number'
COMPANIES=['한빛','나라','미래','두레','다리','희망','누림','보람']
IDS=['831304','218079','851206','431789','782019','891255','324981','819736']
CASES=['normal']*4+['wrong_company','expired','mixed','no_unit']


def generated(index):
    return sample(CASES[index],('가상 '+COMPANIES[index],IDS[index],f'{63+index},000 천원'),1)


def lock():
    prev=json.loads((DIR/'manifest.json').read_text())
    assert len(set(IDS))==8 and not set(IDS).intersection(r['number'] for r in prev['cases'])
    files={**prev['files'],**{f:digest(ROOT/f) for f in ('tools/number_trial.py','serving/numeric_review.py',
                                                          'docs/number-protocol.md')}}
    specs=[]
    for i,c in enumerate(CASES):
        # Identical layout contract, no company, amount or image reused from H01-H08.
        original=next(r for r in prev['cases'] if r['case']==c)
        specs.append(dict(key=f'N{i+1:02}',case=c,sha256=sha256(generated(i)).hexdigest(),
                          spans=original['spans'],types=original['types'],expected=REASONS[c],
                          number=IDS[i],name='가상'+COMPANIES[i],amount=(63+i)*1000000))
    EXTRA.mkdir(exist_ok=True)
    with (EXTRA/'manifest.json').open('x') as f:
        json.dump(dict(files=files,cases=specs),f,indent=2,ensure_ascii=False)
        f.write('\n')


def run(model,folder,dest):
    spec=json.loads((EXTRA/'manifest.json').read_text())
    for path,h in spec['files'].items():
        if digest(ROOT/path)!=h:
            raise ValueError(path)
    pipe=Pipeline(model,folder,DIR/'heads.json')
    dest.mkdir(parents=True,exist_ok=False)
    records=[]
    for i,s in enumerate(spec['cases']):
        pdf=generated(i)
        assert sha256(pdf).hexdigest()==s['sha256']
        path=dest/s['key']
        path.mkdir()
        (path/'input.pdf').write_bytes(pdf)
        times=[]
        for iteration in range(2):
            start=perf_counter()
            original,parts=pipe.analyze(pdf,STAMP)
            timing=original.pop('timing_ms')
            t=perf_counter()
            result=reread(pdf,original)
            timing['digit_extra']=round((perf_counter()-t)*1000,2)
            result['http']=send_mock(result)
            timing['through_mock']=round((perf_counter()-start)*1000,2)
            times.append(timing)
            score=dict(kor=grade(s,original,'adapted'),digits=grade(s,result,'adapted'))
            def ids(r):
                return [a['value'] for doc in r['docs'] for a in doc['rows'] if a['slot']=='기업번호']
            expected=[s['number']]*len(s['spans'])
            if s['case'] in ['wrong_company','mixed']:
                expected[1]='720303'
            expected=[v for v,k in zip(expected,s['types']) if k!=3]
            for method,r in [('kor',original),('digits',result)]:
                values=ids(r)
                score[method]['id_exact']=sum(v==w for v,w in zip(values,expected))
                score[method]['id_total']=len(expected)
            result['previous']=original['adapted']
            if iteration==0:
                first=result
                for j,part in enumerate(parts,1):
                    (path/f'doc-{j}.pdf').write_bytes(part)
            elif result!=first:
                raise ValueError('inconsistent run')
        records.append(dict(key=s['key'],result=result,score=score,times=times))
        print(s['key'],s['case'],result['adapted']['issues'],result['http']['action'],flush=True)
    summary={m:{k:sum(r['score'][m][k] for r in records) for k in records[0]['score'][m]}
             for m in ('kor','digits')}
    summary['median_ms']={k:median(t[k] for r in records for t in r['times']) for k in times[0]}
    report=dict(synthetic=True,manifest=digest(EXTRA/'manifest.json'),summary=summary,records=records)
    (dest/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(summary)


if __name__=='__main__':
    if sys.argv[1]=='--freeze':
        lock()
    else:
        run(*map(Path,sys.argv[1:]))
