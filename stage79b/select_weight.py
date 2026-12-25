from audit79 import *
from stage79b.policy import refine
batches=[development(n) for n in ['76','77','78']]+[(rows(R/'output.jsonl'),list(jobs()))]
cache={id(r):check(r) for data,ex in batches for r in data}
for w in [0,.25,.5,.75,1.,1.5]:
 for data,ex in batches:
  def simple(r):
   return dict(guard=r['prior78'],new=refine(dict(r,first79=r['new']),w),plain=r['prior78'],raw=r['prior78'])
  stats=[]
  for v,g in collect(data,ex,lambda r:dict(cache[id(r)],new=simple(r)['new'])).items():
   if v=='repeat':continue
   a,b,c,*_=analyze(g)
   stats.append((next(x['unmarked'] for x in b if x['budget']=='p20' and x['method']=='new'),sum(e['new']!=e['y'] for e in c),sum(e['new']!=e['y']==e['guard'] for e in c)))
  print(w,stats,flush=True)
