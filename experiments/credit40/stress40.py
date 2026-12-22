"""Private-data-free reproduction on the same synthetic fixture as stage 39."""
import sys,json,tempfile
from pathlib import Path
from contextlib import redirect_stdout
import numpy as np
from train38 import partition,make,KINDS
from stress38 import dataset,previous
from engine40 import prepare,transform
from policy38 import networks
from score40 import score
import risk40

def run(folder):
    base=networks()['print']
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
    rows=[(transform(x,'original'),y) for x,y in gen(391,640,7,faces)]
    list(gen(392,240,8,faces))
    refs=json.loads((Path(__file__).parent/'evidence'/'synthetic-39.json').read_text())
    nets,meta=prepare(base,rows,folder,refs['training']['trained'])
    rule=risk40.build(nets['cnn'],list(gen(393,200,8,faces)),list(gen(394,200,8,faces)))
    report=score(nets,rule,([v] for v in gen(395,400,9,held)))
    report.update(domain='development synthetic replay only',setup=meta,rule=rule)
    return report

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp,redirect_stdout(sys.stderr):
        result=run(Path(temp)/'models')
    print(json.dumps(result,indent=2,allow_nan=False))
