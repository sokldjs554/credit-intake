"""Portable, offline replay from numeric scores and hashes."""
import json,sys,csv
from hashlib import sha256
from audit67 import aggregate,R,rows,table
from stage67.review import queue


def verify():
    for file,digest in json.loads((R/'digests.json').read_bytes()).items():
        if sha256((R/file).read_bytes()).hexdigest()!=digest:
            raise ValueError(file)
    tables=aggregate()
    tables['review.csv']=table(list(queue(rows(R/'new.jsonl'))))
    for name,text in tables.items():
        if (R/name).read_bytes()!=text.encode():
            raise ValueError(name)
    result=json.loads(tables['summary.json'])
    if result['automatic_registration']:
        raise ValueError('registration must be disabled')
    return result


if __name__=='__main__':
    s=verify()
    print('67단계 기록 검산 통과 · 실제 추론 미실행')
    with (R/'comparison.csv').open(encoding='utf8') as f:
        for x in csv.DictReader(f):
            if x['method'] in ('prior','candidate') and 'repeat' not in x['group']:
                print(x['group'],x['method'],'복원',x['exact_docs'],'다쪽 신청서',x['multi_exact'],
                      '미표시',x['unmarked'],'검수',x['review'])
    print('교체 기준',s['gate'],'자동 등록 없음')
