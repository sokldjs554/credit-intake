"""Verify original stage 06 against stage 05. No model calls, no new data."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
from random import Random
import json
import platform
from evaluation import review
from tools.check_review import replay_review, verify_review
from tools.checks import fixtures
from data.pairs import make_pairs

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'records/06'


def random_checks():
    rng=Random(614)
    for _ in range(500):
        n=rng.randint(1,20)
        starts=[p for p in range(2,n+1) if rng.random()<.35]
        rng.shuffle(starts)
        ranges=review.split_ranges(n,starts)
        assert [p for a,b in ranges for p in range(a,b+1)]==list(range(1,n+1))
        assert [a for a,b in ranges]==[1]+sorted(starts)
        pool=[(f'P{k%6}',2+k//6,rng.randrange(-20,21)/10) for k in range(rng.randrange(150))]
        rng.shuffle(pool)
        ranked=sorted((abs(z),p,i) for p,i,z in pool)
        assert review.select_review(pool)==[(p,i) for _,p,i in ranked[:len(pool)//10]]
        rows=[(p,i,rng.choice(['continue','same_type','cross_type']),rng.randint(0,1)) for p,i,_ in pool]
        wrong=[r for r in rows if (r[2]!='continue')!=r[3]]
        by_type=Counter(r[2] for r in wrong)
        exact=sum(not any(r[0]==p for r in wrong) for p in {row[0] for row in rows})
        assert review.score(rows)==dict(missed_same=by_type['same_type'],missed_cross=by_type['cross_type'],
            false_splits=by_type['continue'],exact_packets=exact)


def main():
    report=json.loads((FOLDER/'submission.json').read_text())
    previous=(ROOT/'records/05/submission.json').read_bytes()
    assert sha256(previous).hexdigest()==report['submission_sha256']
    assert sha256((ROOT/'evaluation/review.py').read_bytes()).hexdigest()==report['source_sha256']
    tests=verify_review(vars(review))
    assert tests==report['tests']
    random_checks()
    rows=[dict(packet=f'P{i:02}',page=j,left=l,right=r,target=y,relation=k)
          for i,g in enumerate(fixtures()[6:],1) for j,(l,r,y,k) in enumerate(make_pairs(g),2)]
    raw=json.loads(previous)['transfer']['runs']
    result={}
    for mode in ['single','pair']:
        run=raw[mode][-1]
        replay=replay_review(vars(review),rows,run['development_logits'],run['diagnostics'])
        assert json.loads(json.dumps(replay))==report['development_replay'][mode]
        picks=set(replay['selected'])
        count=Counter()
        corrected=0
        remaining=Counter()
        for row,z in zip(rows,run['development_logits']):
            if (row['packet'],row['page']) in picks:
                count[row['left'],row['right']]+=1
                corrected+=int((z>=0)!=row['target'])
            elif (z>=0)!=row['target']:
                remaining[row['packet']]+=1
        result[mode]=dict(replay=replay,unique_selected=len(count),max_repeat=max(count.values()),
                          corrected=corrected,remaining_by_packet=dict(remaining))
        print(mode,len(count),max(count.values()),corrected,remaining)
        for k in ['before','review_simulation']:
            print(k,replay[k]['metrics'])
    out=dict(python=platform.python_version(),source_sha256=report['source_sha256'],
             submission_sha256=report['submission_sha256'],tests=tests,random_checks=500,
             synthetic=True,review_is_oracle=True,results=result)
    (FOLDER/'recheck.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    main()
