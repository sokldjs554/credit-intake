from collections import Counter,defaultdict
from time import perf_counter
import numpy as np
from metrics37 import compare,summary
from stage36 import c,old,interval
from policy37 import exact
import risk40

def score(nets,rule,pages):
    states=defaultdict(list)
    edits=Counter()
    chars=0
    times=defaultdict(list)
    delta=defaultdict(list)
    different=Counter()
    calls=defaultdict(Counter)
    preds=[]
    pg=n=0
    names=list(nets)
    for part in pages:
        if not part:continue
        pg+=1
        for x,y in part:
            chars+=len(y)
            texts={}
            i=n%len(names)
            for k in names[i:]+names[:i]:
                start=perf_counter()
                p=exact(nets[k],x,True)
                times[k].append(1000*(perf_counter()-start))
                texts[k]=p.text
                calls[k][p.calls]+=1
                states[k].append(old.state(p.text,y))
                edits[k]+=c.edits(y,p.text)
                if k=='cnn':preds.append(p)
            for k in names:different[k]+=int(texts[k]!=texts['cnn'])
            n+=1
        for k in names:
            m=len(part)
            delta[k].append((m,states[k][-m:].count('correct')-states['cnn'][-m:].count('correct')))
    if not n:return dict(n=0,pages=0,registration=False)
    result={}
    for k in names:
        v=summary(states[k])
        c.require(v['n']==n==len(times[k])==sum(calls[k].values()),'측정 분모 오류')
        result[k]=dict(**v,cer=edits[k]/chars,p50=float(np.median(times[k])),
            p95=float(np.percentile(times[k],95)),seconds=sum(times[k])/1000,
            changes=compare(states['cnn'],states[k]),changed_text=different[k],calls=calls[k],
            delta_pp=100*(v['correct']-states['cnn'].count('correct'))/n,
            ci95=interval(delta[k]))
    return dict(n=n,pages=pg,metrics=result,confidence=risk40.evaluate(rule,preds,states['cnn']),
                registration=False)

def show(name,r):
    print(name,r['pages'],'장',r['n'],'칸',r.get('balance',''))
    if not r['n']:
        print('미사용 채점 가능 표본이 없어 신규 성능 미검증')
        return
    for k,v in r['metrics'].items():
        print(k,'정답',v['correct'],'오기입',v['wrong'],'보류',v['hold'],'CER',format(v['cer'],'.2%'),
            'p50/p95 ms',round(v['p50'],3),round(v['p95'],3),'CNN 대비 변경',v['changed_text'],'차이 %p 95%',v['ci95'])
    u=r['confidence']
    for key in ('brier','ece'):print(key,'보정 전후',round(u['before'][key],6),round(u['after'][key],6))
    print('보정 전 검수 27.5%',u['uncalibrated_review'])
    for k in ('27.5pct','strict'):print('CNN 검수',k,u['review'][k])
    print('자동 등록 없음',flush=True)
