"""Stage 32 review. Separate reference based on tied score blocks and rational risk."""
from fractions import Fraction
from random import Random
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
import json,copy,sys
from credit32.my_policy32 import choose,measure,accept
from check32 import CAL

def compare(rows,bps,capacity):
    snapshots=copy.deepcopy(rows)
    # Add one score group at a time. No rows at a nonpositive score can pass.
    blocks=defaultdict(list)
    for r in rows:
        if r["same"] and r["score"]>0:
            blocks[r["score"]].append(r["exact"])
    values=sorted(blocks,reverse=True)+[0.0]
    a=w=0
    possible=[]
    for i,s in enumerate(values[:-1]):
        a+=len(blocks[s])
        w+=blocks[s].count(False)
        if Fraction(w,a)<=Fraction(bps,10000) and len(rows)-a<=capacity:
            possible.append((a,values[i+1],w))
    n,t,errors=max(possible,default=(0,None,0))
    ans=choose(rows,bps,capacity)
    assert ans==t and choose(rows[::-1],bps,capacity)==t
    assert measure(rows,t)==dict(correct=n-errors,wrong=errors,hold=len(rows)-n,risk=errors/n if n else None)
    assert rows==snapshots
    return n,errors,t

def main():
    rng=Random(32001)
    for _ in range(1000):
        rows=[dict(same=rng.random()>.2, score=rng.choice([0,.1,.125,.25,.3,.5,.6,.8,.9,1]),exact=rng.random()<.8) for __ in range(rng.randrange(50))]
        compare(rows,rng.choice([0,1,100,1000,2500,5000,9999,10000,rng.randrange(10001)]),rng.randrange(len(rows)+1))
    hundred=[dict(same=True,score=.7,exact=i>0) for i in range(100)]
    assert compare(hundred,100,0)==(100,1,0.)
    assert compare(hundred,99,0)==(0,0,None)
    assert not accept(True,.7,.7)
    rows=json.loads(Path(sys.argv[1]).read_text())
    assert sorted((r['score'],int(r['same']),int(r['exact'])) for r in rows)==CAL
    report={'synthetic_cases':1000,'orders_per_case':2,'mismatches':0,'seed':32001,'calibration_n':len(rows),
            'source_sha256':sha256(Path('credit32/my_policy32.py').read_bytes()).hexdigest(),'calibration_matches':True}
    for bps in (0,100):
        n,w,t=compare(rows,bps,len(rows))
        need=len(rows)-n
        assert compare(rows,bps,need-1)[2] is None
        assert compare(rows,bps,need)[2]==t
        report[str(bps)+'bps']={'threshold':t,'wrong':w,'correct':n-w,'min_capacity':need}
    t0,t1=(report[k]['threshold'] for k in ('0bps','100bps'))
    diff=[r for r in rows if r['same'] and t1<r['score']<=t0]
    report['additionally_retained']={'correct':sum(r['exact'] for r in diff),'wrong':sum(not r['exact'] for r in diff)}
    print(report)
    Path('independent.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
