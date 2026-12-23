"""Offline check of recorded scores, decisions, metrics, repeatability and data manifests."""
import csv
from hashlib import sha256
import json
import audit66 as a
import audit66b as b
from stage65.plan import spec as previous
from stage66.plan import spec as first
from stage66b.plan import spec as second
from stage66.paired import compare


def verify():
    with (a.R.parent/'64/splits.csv').open(encoding='utf8') as f:
        seen={d['issuer'] for d in csv.DictReader(f)}
    saved=set()
    for s in [previous(),first(),second()]:
        if seen.intersection(s['issuers']):
            raise ValueError('issuer overlap')
        seen.update(s['issuers'])
        for i,g in enumerate(s['packets']):
            for k in g:
                doc=s['docs'][k]
                if doc['issuer']!=s['issuers'][i] or saved.intersection(doc['pixels']):
                    raise ValueError('mapping or exact duplicate')
                saved.update(doc['pixels'])
    results=[]
    for audit in (a,b):
        folder=audit.R
        hashes=json.loads((folder/'digests.json').read_bytes())
        for name,digest in hashes.items():
            if sha256((folder/name).read_bytes()).hexdigest()!=digest:
                raise ValueError(name)
        tables=audit.aggregate()
        tables['paired.csv']=compare(folder)
        if audit is b:
            from stage66b.legacy import trace
            tables['legacy.csv']=trace()
        for name,data in tables.items():
            if name not in hashes or (folder/name).read_bytes()!=data.encode():
                raise ValueError(name)
        result=json.loads(tables['summary.json'])
        if result['automatic_registration']:
            raise ValueError('automatic registration')
        results.append(result)
    return results


if __name__=='__main__':
    for stage,result in zip(('66A','66B'),verify(),strict=True):
        print(stage,'저장 기록 검산 통과 · 실제 추론 미실행')
        for variant in ('original','jpeg','reordered','long_original','long_jpeg'):
            for method,x in result['counts'][variant].items():
                if method in ('prior','phase_a','candidate','strict'):
                    print(variant,method,'복원',x['exact_docs'],'다쪽',x['multi_hit'],
                          '다쪽 신청서',x.get('multi_exact',0),'검수',x['review'],
                          '미표시 오류',x['silent']+x['silent_fp'])
        print('교체 기준',result['gate'],'비용',result['budget'],'자동 등록 없음')
