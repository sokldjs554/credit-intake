"""Frozen candidates for stage 33. No financial inputs during calibration."""
import json,hashlib,sys,os,time,platform
from pathlib import Path
from collections import Counter
from time import perf_counter
import torch, numpy as np, cv2
from credit29 import data
from credit29.reader import Reader,setup,agreement,frozen
from credit29.evaluate import result,summary
from my_policy32 import choose,accept,measure

REF=Path('records/29')
def write(p,d):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    tmp.replace(p)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def read_pair(nets,image):
    a=nets['res'].read(image,'beam')
    b=nets['rawaug'].read(image)
    start=perf_counter()
    score=agreement(a,b)
    same=bool(a[0]) and a[0]==b[0]
    elapsed=a[3]+b[3]+1000*(perf_counter()-start)
    return a,b,score,same,elapsed

def run(nets,image,policy):
    base=nets['noise'].read(image)
    a,b,score,same,elapsed=read_pair(nets,image)
    out={'noise':(base[0],base[3]),'res':(a[0],a[3]),'rawaug':(b[0],b[3])}
    for name,t in [('review',policy['threshold']),('policy32',policy['policy32']['threshold'])]:
        start=perf_counter()
        pred=a[0] if accept(same,score,t) else ''
        out[name]=(pred,elapsed+1000*(perf_counter()-start))
    return out

def freeze_compare(root):
    setup()
    models,logs=root/'models',root/'logs'
    ref=json.loads((REF/'freeze.json').read_text())
    nets={k:Reader(k,models,logs) for k in ('res','rawaug','noise')}
    cal=[]
    for _,_,im,y in data.load('ORAND',models,'cal'):
        a,b,score,same,_=read_pair(nets,im)
        cal.append(dict(score=score,same=same,exact=a[0]==y))
    if len(cal)!=200:raise RuntimeError('unexpected calibration count')
    # Original strict zero-error calibration and the previously defined 100bp/55 scenario.
    t=max([0.0]+[r['score'] for r in cal if not r['exact']])
    u=choose(cal,100,55)
    m=measure(cal,t)
    alt=measure(cal,u)
    if m['wrong'] or (u is not None and (alt['hold']>55 or alt['risk']>.01)):
        raise RuntimeError('calibration check failed')
    flags={k:n.info['sha256']==ref['models'][k]['sha256'] for k,n in nets.items()}
    p=dict(pair=['res','rawaug'],decoder='beam',strict=True,temperature=1.6,
           threshold=t,cal=200,retained=m['correct'],wrong=m['wrong'],models={k:n.info for k,n in nets.items()},
           reference_bytes_match=flags,reference_threshold_match=t==ref['threshold'],
           policy32=dict(max_bps=100,capacity=55,threshold=u,feasible=u is not None,calibration=alt),
           runtime=dict(python=platform.python_version(),torch=str(torch.__version__),opencv=cv2.__version__,numpy=np.__version__))
    write(logs/'freeze.json',p)
    print('보정 완료 · 30버전 바이트 일치',flags,'임계값',t,'32단계',u,flush=True)
    p,nets=frozen(models,logs)
    rows=[]
    for bank,idx,im,y in data.load('ORAND',models,'lock'):
        out=run(nets,im,p)
        rows.append(dict(source=bank,index=idx,digits=len(y),**{k:result(y,*pair) for k,pair in out.items()}))
    if len(rows)!=757:raise RuntimeError('lock count')
    metrics={k:summary(rows,k) for k in out}
    counts=Counter(r['res'][0]+'_'+r['policy32'][0] for r in rows)
    write(logs/'paired.json',dict(n=len(rows),freeze=sha(logs/'freeze.json'),metrics=metrics,res_to_policy32=counts,
              note='ORAND locked subset previously evaluated, same rows, not an unseen dataset'))
    with (logs/'paired-rows.jsonl').open('w') as f:
        for row in rows:print(json.dumps(row),file=f)
    for k,v in metrics.items(): print(k,v['correct'],v['wrong'],v['hold'],v['cer'])
    print('기존 ORAND 757칸 재검증 완료',flush=True)
