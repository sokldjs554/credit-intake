"""Offline audit. Uses only Python 3.10+ standard library."""
import csv
import hashlib
import json
from collections import Counter,defaultdict

from audit64 import R, aggregate, rows, table
from stage64.review import pending


def require(condition, name):
    if not condition:
        raise ValueError(name)


def verify():
    for name,digest in json.loads((R/'digests.json').read_bytes()).items():
        require(hashlib.sha256((R/name).read_bytes()).hexdigest()==digest,name)
    with (R/'splits.csv').open(encoding='utf8') as f:
        docs=list(csv.DictReader(f))
    owners=defaultdict(set)
    pos=Counter()
    pages=[]
    for i,d in enumerate(docs):
        split=d['split']
        owners[d['issuer']].add(split)
        a,b=int(d['first0']),int(d['last0'])
        require(pos[split]==a<=b,'offset')
        pos[split]=b+1
        if split=='train':
            pages.extend([i]*(b-a+1))
    require(all(len(x)==1 for x in owners.values()),'overlap')
    require(pos==dict(train=1297,cal=185,test=73,long=15),'pages')
    pairs=rows(R/'pairs.jsonl')
    seen=set()
    for x in pairs:
        i,j=x['left'],x['right']
        require(i>=0 and j>=0 and i!=j and (i,j) not in seen,'duplicate')
        seen.add((i,j))
        require(x['target']==int(pages[i]!=pages[j]),'label')
        if x['target']:
            require(i==int(docs[pages[i]]['last0']) and j==int(docs[pages[j]]['first0']),'boundary')
        else:
            require(i+1==j,'continuation')
        require(not(x['hard'] and x['target']),'hard negative')
    log=json.loads((R/'training.json').read_bytes())['training']
    require(len(pairs)==log['pairs'] and sum(x['hard'] for x in pairs)==log['hard']
            and sum(x['target'] for x in pairs)==log['positive'],'train')
    files=aggregate()
    for name,value in files.items():
        require((R/name).read_bytes()==value.encode(),name)
    require(files['review.csv']==table(pending(rows(R/'fusion.jsonl'))),'queue')
    s=json.loads(files['summary.json'])
    require(s['automatic_registration'] is False,'registration')
    return s


if __name__=='__main__':
    summary=verify()
    print('64단계 저장 기록 검산 통과 · 신규 추론 없음')
    for key in ('original','jpeg'):
        for model in ('legacy','fusion'):
            x=summary['counts'][key][model]
            print(key,model,'정확 복원',x['exact_docs'],'다쪽',x['multi_hit'],
                  '표시 없는 오류',x['silent']+x['silent_fp'])
    print('교체 기준',summary['gate'],'자동 등록 없음')
