"""Score sealed predictions, including answers potentially missed by the review budget."""
from pathlib import Path
import json,sys
from stage86.audit import spans,table
from .data import batches,reference
from .risk import review
from .plan import R

METHODS=('old','net','vit','split')


def gather(name,root,fit):
    edges,documents=[],[]
    for v,i,s,g,args in batches(name,root):
        rows=review(*args,fit=fit)
        ref=reference(s,g)
        meta=dict(issuer=s['issuers'][i-1],cohort=('fresh' if i<=6 else 'other') if name=='120' else 'calibration',
                  condition=v,packet=i)
        for t,r in zip(ref,rows,strict=True):
            if r['automatic_registration'] or ((r['protected'] or r['mandatory'] or r['old']!=r['split']
                      or r['conflict']) and not r['flag120']):
                raise ValueError('unsafe review')
            edges.append(dict(**meta,truth=t,**r))
        predicted={k:spans([r[k] for r in rows]) for k in METHODS}
        for key,span in zip(g,spans(ref),strict=True):
            a=s['docs'][key]
            documents.append(dict(**meta,key=key,title=a['title'],pages=a['pages'],
                **{k:int(span in value) for k,value in predicted.items()}))
    return edges,documents


def metrics(edges,docs):
    out=dict(n=len(edges),starts=sum(x['truth'] for x in edges),docs=len(docs),multi=sum(d['pages']>1 for d in docs))
    for k in METHODS:
        bad=[r for r in edges if r[k]!=r['truth']]
        baseline='net' if k=='vit' else 'old'
        out[k]=dict(errors=len(bad),over=sum(x[k] for x in bad),miss=sum(1-x[k] for x in bad),
                    exact=sum(x[k] for x in docs),multi_exact=sum(x[k] for x in docs if x['pages']>1),
                    fixed=sum(x[baseline]!=x['truth']==x[k] for x in edges),
                    lost=sum(x[baseline]==x['truth']!=x[k] for x in edges))
    for suffix in ('','120'):
        bad=[x for x in edges if x['truth']!=x['split']]
        f='flag'+suffix
        p='priority'+suffix
        out['review'+suffix]=dict(alerts=sum(x[f] for x in edges),priority=sum(x[p] for x in edges),
           silent=sum(not x[f] for x in bad),outside=sum(not x[p] for x in bad),
           correct_flagged=sum(x[f] and x['truth']==x['split'] for x in edges),
           brier=round(sum((x['risk'+suffix]-int(x['truth']!=x['split']))**2 for x in edges)/len(edges),6))
    out.update(removed=sum(x['removed'] for x in edges),removed_errors=sum(x['removed'] for x in bad))
    return out


def report(root=R,write=False):
    cfg=json.loads((root/'risk.json').read_bytes())
    e,d=gather('120',root,cfg)
    r={'calibration':metrics(*gather('119',root,cfg)),'all':metrics(e,d)}
    for k in ('cohort','issuer','condition'):
        r[k]={v:metrics([x for x in e if x[k]==v],[x for x in d if x[k]==v]) for v in sorted({x[k] for x in e})}
    fresh=r['cohort']['fresh']
    r['vit_pass']=all(fresh['vit'][k]<fresh['net'][k] for k in ('over','miss'))
    def improves(a):
        b,c=a['review'],a['review120']
        return (a['removed_errors']==0 and c['correct_flagged']<b['correct_flagged']
                and c['silent']<=b['silent'] and c['outside']<=b['outside'])
    r['risk_pass']=all(map(improves,r['cohort'].values()))
    for file,data in [('boundaries.csv','\ufeff'+table(e)),('documents.csv','\ufeff'+table(d)),
                      ('result.json',json.dumps(r,ensure_ascii=False,indent=2)+'\n')]:
        path=root/'test'/file
        if write:
            with path.open('xb') as f:f.write(data.encode())
        elif path.read_bytes()!=data.encode():raise ValueError('drift '+file)
    return r


if __name__=='__main__':
    r=report(Path(sys.argv[1]),'--write' in sys.argv)
    print(json.dumps(r['all']))
