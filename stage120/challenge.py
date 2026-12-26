"""Separate follow-up after primary scoring. Never rewrite 120 decisions."""
from stage86.audit import table,spans
from .data import batches,reference
from .risk import review
from .plan import R
from pathlib import Path
import sys,json


def guard(rows):
    # The text-only decision remains if weak visual restart is contradicted.
    out=[]
    for x in rows:
        veto=x['reason']=='visual_restart' and x['vit_prob']<.40
        disagree=not x['split'] and x['prob']>=.93 and x['start']>=.80 and x['end']>=.70 and x['vit_prob']>=.40
        out.append(dict(**x,veto=bool(veto),disagree=bool(disagree),proposal=x['old'] if veto else x['split'],
                        alert=bool(x['flag120'] or veto or disagree),urgent=False))
    queue=sorted((x for x in out if x['alert']),key=lambda x:(not x['priority120'],not x['disagree'],x['rank120'],x['right']))
    for x in queue[:len(out)//5]:x['urgent']=True
    return out


def score(name,root):
    edges,docs=[],[]
    for v,i,s,g,args in batches(name,root):
        fresh=i<=6 if name=='120' else s['issuers'][i-1] in s['fresh']
        meta=dict(condition=v,issuer=s['issuers'][i-1],packet=i,cohort='fresh' if fresh else 'other')
        items=guard(review(*args))
        ref=reference(s,g)
        for x,y in zip(items,ref,strict=True):
            if x['automatic_registration'] or ((x['mandatory'] or x['protected'] or x['proposal']!=x['old']) and not x['alert']):
                raise ValueError('unsafe proposal')
            edges.append(dict(**meta,truth=y,**x))
        bounds={k:spans([r[k] for r in items]) for k in ('old','split','proposal')}
        for key,b in zip(g,spans(ref),strict=True):
            docs.append(dict(**meta,key=key,**{k:int(b in vals) for k,vals in bounds.items()}))
    return edges,docs


def metric(rows,docs):
    out=dict(n=len(rows),docs=len(docs))
    for k,f,p in [('old','before_flag','old_priority'),('split','flag','priority'),
                  ('risk_only','flag120','priority120'),('proposal','alert','urgent')]:
        field='split' if k=='risk_only' else k
        wrong=[x for x in rows if x['truth']!=x[field]]
        out[k]=dict(over=sum(x[field] for x in wrong),miss=sum(1-x[field] for x in wrong),errors=len(wrong),
                    alerts=sum(x[f] for x in rows),silent=sum(not x[f] for x in wrong),
                    unnecessary=sum(x[f] for x in rows if x['truth']==x[field]),
                    outside=sum(not x[p] for x in wrong),exact=sum(x[field] for x in docs),
                    released_errors=sum(not x[f] and x['flag'] for x in wrong))
    return out


def run(root=R,write=False):
    e,d=score('120b',root)
    r={'previous_panel_development':metric(*score('120',root)),'all':metric(e,d)}
    for k in ('condition','issuer','cohort'):
        r[k]={v:metric([x for x in e if x[k]==v],[x for x in d if x[k]==v]) for v in sorted({x[k] for x in e})}
    for file,data in [('boundaries.csv','\ufeff'+table(e)),('documents.csv','\ufeff'+table(d)),
                      ('result.json',json.dumps(r,ensure_ascii=False,indent=2)+'\n')]:
        path=root/'confirm'/file
        if write:
            with path.open('xb') as f:f.write(data.encode())
        elif path.read_bytes()!=data.encode():raise ValueError(file)
    return r


if __name__=='__main__':
    print(run(Path(sys.argv[1]),'--write' in sys.argv)['all'])
