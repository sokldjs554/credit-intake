"""No downloads or external dependencies. Recompute stage 65 recorded decisions."""
import csv
from hashlib import sha256
import json
from audit65 import R,aggregate
from stage65.plan import spec


def verify():
    for filename,digest in json.loads((R/'digests.json').read_bytes()).items():
        if sha256((R/filename).read_bytes()).hexdigest()!=digest:
            raise ValueError(filename)
    with (R.parent/'64/splits.csv').open(encoding='utf8') as f:
        seen={d['issuer'] for d in csv.DictReader(f)}
    s=spec()
    if seen.intersection(s['issuers']):
        raise ValueError('issuer overlap')
    for i,g in enumerate(s['packets']):
        if any(s['docs'][k]['issuer']!=s['issuers'][i] for k in g):
            raise ValueError('issuer mapping')
    tables=aggregate()
    from stage65.paired import compare
    tables["paired.csv"]=compare()
    for filename,data in tables.items():
        if (R/filename).read_bytes()!=data.encode():
            raise ValueError(filename)
    out=json.loads(tables['summary.json'])
    if out['automatic_registration']:
        raise ValueError('automatic registration')
    return out


if __name__=='__main__':
    s=verify()
    print('65단계 저장 기록 검산 통과 · 실제 추론 미실행')
    for v in ['original','jpeg']:
        for m in ['fusion','guarded']:
            x=s['counts'][v][m]
            print(v,m,'정확 복원',x['exact_docs'],'다쪽',x['multi_hit'],'다쪽 신청서',x['multi_exact'],
                  '미표시 오류',x['silent']+x['silent_fp'])
    print('교체 기준',s['gate'],'비용',s['budget'],'자동 등록 없음')
