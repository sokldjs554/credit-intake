"""Independent pairwise graph audit of the submitted three functions."""
import json, random, hashlib, unicodedata,copy
from credit31.my_split import components,split_pages
from pathlib import Path

def key(v):
    if type(v)!=str:return None
    v=unicodedata.normalize('NFKC',v).strip().casefold()
    return None if v in ('unknown','n/a','null','none','-','','미상') else v

def check(rows):
    ref={r['id']:tuple(key(r.get(f)) for f in ['writer','transaction','template']) for r in rows}
    todo=set(ref)
    expected={}
    groups=set()
    while todo:
        pending=[todo.pop()]
        group=set(pending)
        while pending:
            i=pending.pop()
            more={j for j in todo if any(a!=None and a==b for a,b in zip(ref[i],ref[j]))}
            group.update(more)
            todo-=more
            pending.extend(more)
        groups.add(frozenset(group))
        b=int(hashlib.sha256(('credit31/v1/'+min(group)).encode()).hexdigest()[:16],16)%100
        z='quarantine' if any(None in ref[i] for i in group) else ['train','dev','cal','lock'][sum(b>=t for t in (70,80,85))]
        expected.update(dict.fromkeys(group,z))
    for data in (rows,list(reversed(rows))):
        before=copy.deepcopy(data)
        out=components(data)
        assert len(out)==len(groups) and set(map(frozenset,out))==groups
        assert split_pages(data)==expected and before==data
    return len(groups)

stats=dict(cases=0,pages=0,groups=0)
for seed in range(300):
    rng=random.Random(seed)
    rows=[]
    for i in range(rng.randint(1,53)):
        r={'id':f'page-{i:04}','amount':rng.choice([3,5])}
        for f in ('writer','transaction','template'):
            n=rng.randrange(100)
            if n<3:continue
            if n<9:r[f]=rng.choice([None,4,' 미상 ','ＵＮＫＮＯＷＮ','－',False,''])
            else:r[f]=rng.choice(['W',' ｗ','w'])+str(rng.randrange(65))
        rows.append(r)
    stats['cases']+=1
    stats['pages']+=len(rows)
    stats['groups']+=check(rows)
print(stats)
Path('independent.json').write_text(json.dumps(dict(**stats,synthetic=True,seed_range=[0,299],orders=2,source_sha256=hashlib.sha256(Path('credit31/my_split.py').read_bytes()).hexdigest(),mismatches=0),indent=2))
