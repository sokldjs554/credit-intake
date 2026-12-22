"""Separate CPU experiment without any AI Hub inputs. Run from credit33-replay."""
from collections import Counter
from contextlib import redirect_stdout
import json,sys
import numpy as np
import policy37 as ocr
import policy38 as ranks
import policy39 as p
import train39 as tr
from train38 import partition,make,KINDS
from metrics39 import Study
from stress38 import dataset,previous

def run():
    net=ranks.networks()
    seen=previous()
    faces=['OpenSans-Regular.ttf','DejaVuSansCondensed-Bold.ttf','NotoSans-Regular.ttf']
    held=['NotoSerif-Bold.ttf','OpenSans-CondBold.ttf','NotoSans-Italic.ttf']
    for seed,n,k,fonts in [(3830,480,7,faces),(3831,240,7,faces),(3832,240,8,faces),(3833,800,9,held)]:
        for _ in dataset(seed,n,k,fonts,seen):pass
    def gen(seed,n,k,fonts):
        rng=np.random.default_rng(seed)
        for i in range(n):
            while True:
                y=''.join(map(str,rng.integers(0,10,int(rng.integers(3,9)))))
                if partition(y)==k and y not in seen:break
            seen.add(y)
            yield make(y,fonts[rng.integers(len(fonts))],KINDS[i%8],rng),y
    examples=[]
    train=[]
    for x,y in gen(391,640,7,faces):
        raw={k:ocr.exact(net[k],x,True) for k in ('print','old')}
        examples.extend((v,t==y) for t,v in ranks.features(raw).items())
        train.append((tr.transform(x,'original'),y))
    model={'pair':ranks.fit(examples,28)}
    net['tuned'],log=tr.train(net['print'],train)
    samples=[]
    for x,y in gen(392,240,8,faces):
        base,raw=p.base_read(net,x,model['pair'])
        if p.route(base):
            t=ocr.exact(net['tuned'],x,True)
            samples.extend((f,v==y) for v,f in p.inputs(base,raw,t))
    model['resolver']=ranks.fit(samples,14)
    cal,gate=[p.collect(net,model,gen(s,200,8,faces)) for s in (393,394)]
    rules={k:p.calibrate(cal[k],gate[k]) for k in cal}
    exp=Study(net,model,rules)
    conditions={name:Counter() for name in KINDS}
    for i,(x,y) in enumerate(gen(395,400,9,held)):
        exp.page([(x,y)])
        for k in p.MODES:conditions[KINDS[i%8]][k]+=int(exp.status[k][-1]=='correct')
    report=exp.report()
    report.update(domain='synthetic only',calibration=rules,training=log,per_50=conditions,fonts=held)
    return report
if __name__=='__main__':
    with redirect_stdout(sys.stderr):out=run()
    print(json.dumps(out,indent=2,allow_nan=False))
