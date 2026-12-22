"""Deterministic, disjoint synthetic benchmark. No AI Hub documents are inputs."""
import json,hashlib
from collections import Counter,defaultdict
import numpy as np
from train38 import KINDS,partition,make
from synthetic37 import generate
from eval38 import Study
from policy38 import networks,learn,read_all

def previous():
    dev=['DejaVuSans.ttf','DejaVuSerif.ttf','DejaVuSansMono.ttf']
    seen=set()
    for seed,n,fonts in [(3701,360,dev),(3702,500,dev),
             (3703,1800,['LiberationSans-Regular.ttf','LiberationSerif-Regular.ttf','LiberationMono-Regular.ttf']),
             (3717,2400,['NotoSans-Regular.ttf','NotoMono-Regular.ttf','OpenSans-Regular.ttf'])]:
        seen.update(y for _,y,_ in generate(seed,n,fonts))
    seen.update(map(str,range(10000,15120)))
    seen.update(map(str,range(80000,80700)))
    seen.add('11')
    for seed,fonts,limit in [(3720,dev,200),(3721,['NotoSerif-Regular.ttf','OpenSans-Semibold.ttf','NotoSans-Bold.ttf'],900)]:
        counters=Counter()
        for _,y,k in generate(seed,20000,fonts):
            if y in seen:continue
            if seed==3720 and partition(y)!=7:continue
            if seed==3721 and (partition(y)<8 or counters[k]>=150):continue
            counters[k]+=1
            seen.add(y)
            if sum(counters.values())==limit:break
    return seen

def dataset(seed,n,fold,faces,seen):
    rng=np.random.default_rng(seed)
    for i in range(n):
        while True:
            y=''.join(map(str,rng.integers(0,10,int(rng.integers(2,9)))))
            if y not in seen and partition(y)==fold:break
        seen.add(y)
        k=KINDS[i%len(KINDS)]
        yield make(y,faces[rng.integers(len(faces))],k,rng),y,k

def run():
    nets=networks()
    seen=previous()
    faces=['OpenSans-Regular.ttf','DejaVuSansCondensed-Bold.ttf','NotoSans-Regular.ttf']
    test_fonts=['NotoSerif-Bold.ttf','OpenSans-CondBold.ttf','NotoSans-Italic.ttf']
    folds=[]
    for i,n in enumerate((480,240,240)):
        folds.append([(read_all(nets,x)[0],y) for x,y,k in dataset(3830+i,n,7+i//2,faces,seen)])
    model,meta=learn(folds)
    study=Study(model,meta)
    groups=defaultdict(Counter)
    for x,y,k in dataset(3833,800,9,test_fonts,seen):
        study.add(x,y,nets)
        study.endpage(1)
        groups[k]['n']+=1
        for name,row in study.state.items():groups[k][name]+=int(row[-1]=='correct')
    result=study.report()
    result.update(domain='synthetic only',held_fonts=test_fonts,by_condition=groups,setup=meta,
                  checkpoints={k:r.info['sha256'] for k,r in nets.items()})
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':run()
