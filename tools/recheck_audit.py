"""Reproduce stage 08 scoring with the submitted functions, no network or retraining."""
from pathlib import Path
from hashlib import sha256
import json,platform,random
from collections import Counter
from evaluation import audit as student
from tools.check_audit import check,audit

folder=Path(__file__).resolve().parents[1]/'records/08'


def supplement():
    rng=random.Random(741)
    for _ in range(500):
        ids=list(range(rng.randint(1,15)))
        rows=[(p,j,rng.randrange(2),rng.choice([None,0,1])) for p in ids for j in range(2,rng.randint(3,21))]
        rng.shuffle(rows)
        ref={p:all(y==v for q,i,y,v in rows if q==p) for p in ids}
        assert student.packet_exact(rows)==ref
        candidate={p:rng.choice([True,False]) for p in reversed(ids)}
        tally=Counter(('neither','gained','lost','both')[2*ref[p]+candidate[p]] for p in ids)
        assert student.paired_change(ref,candidate)=={k:tally[k] for k in ['neither','both','lost','gained']}
        a,b,c,d,e,f=[rng.randrange(10)/3 for j in range(6)]
        left=dict(missed_same=a,false_splits=b,exact_packets=c)
        right=dict(missed_same=d,false_splits=e,exact_packets=f)
        assert student.passes_gate(left,right)==(a>d and b>=e and c<=f)


if __name__=='__main__':
    report=json.loads((folder/'submission.json').read_text())
    raw=(folder/'results.json').read_bytes()
    assert sha256(raw).hexdigest()==report['result_sha256']
    assert sha256(Path(student.__file__).read_bytes()).hexdigest()==report['source_sha256']
    passed=check(vars(student))
    data=json.loads(raw)
    result=audit(data,vars(student))
    assert passed==report['tests'] and result==report['audit']
    supplement()
    n=sum(len(run['logits']) for cond in data['conditions'].values()
          for seed in cond['runs'].values() for run in seed.values())
    print('raw logits',n,'extra cases',500)
    record=dict(report,python=platform.python_version(),supplement=500,logit_count=n,audit=result)
    (folder/'recheck.json').write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
