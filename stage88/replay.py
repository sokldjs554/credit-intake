"""Audit live reruns independently from saved records; never mix cohorts."""
import csv,json,sys,importlib,statistics
from pathlib import Path
from stage86.audit import audit,table
R=Path(__file__).resolve().parents[1]/"records"

def files(inputs):
    totals=[];tour=[];risks=[]
    for tag in ('82b','86','86b','86c'):
        old=R/tag/'output.jsonl'
        source=inputs/(tag+'.jsonl') if tag!='86c' else old
        plan=importlib.import_module('stage'+tag+'.plan')
        with source.open()as f,old.open()as before:
            for r,a in zip(map(json.loads,f),map(json.loads,before),strict=True):
                for name in ['new','packet','group','window','relation']:
                    if r[name]!=a[name]:raise ValueError('changed baseline '+tag+'/'+name)
        info=audit(source,plan=plan.jobs,extended=True,safe=True)
        for row in info['total']:
            if row['by']=='all':
                totals.append(dict(cohort=tag,**row))
        for row in info['timing']:
            tour.append(dict(cohort=tag,**{k:v for k,v in row.items() if k!='sector'}))
        pairs=[p for p in info['boundaries'] if p['method']=='86c']
        for v in ['original','reordered','jpeg','low','skew']:
            group=[p for p in pairs if p['group']==v]
            n=len(group)
            for pct in (0,10,20,30,50,100):
                cap=n*pct//100
                first=[p for p in group if p['alert'] and p['rank']<=cap]
                missed=sum(p['wrong']for p in group)-sum(p['wrong']for p in first)
                risks.append(dict(cohort=tag,condition=v,n=n,pct=pct,capacity=cap,checked=len(first),
                                 backlog=sum(p['alert']for p in group)-len(first),outside=missed))
        for key in ('boundaries','documents'):
            yield tag+'-'+key+'.csv',table([{k:v for k,v in row.items() if k!='sector'}
                               for row in info[key] if row['method']=='86c'])
    for key,rows in [('total',totals),('timing',tour),('capacity',risks)]:
        yield key+'.csv',table(rows)

if __name__=='__main__':
    dest=Path(sys.argv[2])
    dest.mkdir(exist_ok=True,parents=True)
    for file,content in files(Path(sys.argv[1])):(dest/file).write_bytes(content.encode('utf-8-sig'))
