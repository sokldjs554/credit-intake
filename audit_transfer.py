"""Offline recount, Python 3.11+ with no third-party imports. No model invocation."""
from collections import Counter
from decimal import Decimal
import json
import random
from pathlib import Path
from statistics import median

BASE=Path(__file__).resolve().parent/'records'
METHODS=('baseline','title','visual','combined')

def read(path):
    return json.loads((BASE/path).read_text(encoding='utf8'))

def rows(path):
    return [json.loads(line) for line in (BASE/path).read_text(encoding='utf8').splitlines()]

def need(ok,why):
    if not ok:
        raise ValueError(why)

def state(v,t):
    return 'hold' if v is None else 'correct' if Decimal(v)==Decimal(str(t)) else 'wrong'

def count(states):
    c=Counter(states)
    return {k:c[k] for k in ('correct','wrong','hold')}

def vlm():
    data=rows('45/vlm.jsonl')
    gold={x['key']:x['values'] for src in ('23/sheets.json','25/statements.json') for x in read(src)}
    cases={ (r['key'],r['mode']):r for r in data }
    keys=[f'b{i}' for i in range(10)]+[f'GS{i}' for i in range(8)]
    expected={(k,m) for k in keys for m in ('page','table')}
    expected.update((k,'masked') for k in ('b0','b6','GS0','GS4'))
    expected.update((k,'repeat') for k in ('b0','GS0'))
    need(set(cases)==expected and len(data)==len(expected),'missing/duplicate VLM cases')
    need(all(len(r['values'])==3 and r['ms']>0 for r in data),'invalid VLM row')
    result={}
    for scope,group in [('group',keys[:10]),('bank',keys[10:]),('all',keys)]:
        s=result[scope]={}
        records={}
        for mode in ('page','table'):
            batch=[cases[k,mode] for k in group]
            labels=[[state(v,t) for v,t in zip(r['values'],gold[r['key']],strict=True)] for r in batch]
            records[mode]=sum(labels,[])
            s[mode]=dict(**count(records[mode]),docs=len(group),
                         exact=sum(x==['correct']*3 for x in labels),
                         p50_ms=round(median(r['ms'] for r in batch),2))
        s['transitions']=dict(Counter(a+'_'+b for a,b in zip(records['page'],records['table'],strict=True)))
        a,b=s['page'],s['table']
        s['improved']=b['correct']>a['correct'] and b['wrong']<=a['wrong']
    controls=[r for r in data if r['mode']=='masked']
    result['masked']=dict(hold=sum(v is None for r in controls for v in r['values']),
                          filled=sum(v is not None for r in controls for v in r['values']),
                          outputs=[r['raw'] for r in controls])
    result['repeats_equal']=sum(cases[k,'table']['raw']==cases[k,'repeat']['raw'] for k in ('b0','GS0'))
    return result

def confusion(t,p):
    need(len(t)==len(p) and set(t+p)<={0,1},'bad boundary')
    tp=sum(a*b for a,b in zip(t,p))
    return tp,sum(p)-tp,sum(t)-tp,int(t==p)

def aggregate(units):
    tp,fp,fn,exact=map(sum,zip(*units))
    return dict(tp=tp,fp=fp,fn=fn,f1=round(2*tp/(2*tp+fp+fn),5),exact=exact,packets=len(units))

def compare(data):
    groups={m:[confusion(r['truth'],r[m]) for r in data] for m in METHODS}
    out={m:aggregate(g) for m,g in groups.items()}
    a,b=out['baseline'],out['combined']
    out['improved']=b['f1']>a['f1'] and b['exact']>a['exact']
    out['comparison_p50_ms']=round(median(r['comparison_ms'] for r in data),2)
    rng=random.Random(4601)
    for ref in ('baseline','title'):
        delta=[]
        for _ in range(5000):
            idx=rng.choices(range(len(data)),k=len(data))
            def metric(m):
                return aggregate([groups[m][i] for i in idx])['f1']
            delta.append(round(metric('combined')-metric(ref),5))
        delta.sort()
        out['combined_minus_'+ref+'_95']=[delta[124],delta[4874]]
    return out

def boundary():
    data=rows('46/results.jsonl')
    packets=read('46/manifest.json')['groups']
    variants=['original','rotate','jpeg35']
    need(len(packets)==24 and len(data)==72 and len({(r['packet'],r['variant']) for r in data})==72,'packet count')
    for row in data:
        need(row['variant'] in variants and 1<=row['packet']<=24,'packet key')
        docs=packets[row['packet']-1]
        if row['variant']=='rotate':
            docs=docs[1:]+docs[:1]
        truth=[int(i==0) for d in docs for i in range(d['pages'])][1:]
        need(row['truth']==truth and row['domain']==docs[0]['domain'],'wrong packet')
        need(row['status']=='review' and row['registration'] is False,'unsafe result')
        starts=[1]+[i for i,b in enumerate(row['combined'],2) if b]+[len(truth)+2]
        need(row['proposed_ranges']==[[a,b-1] for a,b in zip(starts,starts[1:])],'range mismatch')
    return {v:{d:compare([r for r in data if r['variant']==v and d in ('all',r['domain'])])
               for d in (['all','kr','irs','rvl'] if v=='original' else ['all'])} for v in variants}

def evidence(path='45/evidence.jsonl'):
    data=rows(path)
    gold={r['key']:r['values'] for r in read('25/statements.json') if r['scope']=='group'}
    pairs={(k,False) for k in gold}|{(k,True) for k in ('w0','w4','w6','w8')}
    need(len(data)==len(pairs) and pairs=={(r['key'],r['masked']) for r in data},'evidence inputs')
    out={}
    for m in ('model','source','guarded'):
        masked=[f[m] for r in data if r['masked'] for f in r['fields']]
        need(len(masked)==12,'negative sample count')
        normal=[r for r in data if not r['masked']]
        states=[[state(f[m],t) for f,t in zip(r['fields'],gold[r['key']],strict=True)] for r in normal]
        out[m]=dict(count(sum(states,[])),exact=states.count(['correct']*3),
                    no_evidence_fills=sum(v is not None for v in masked))
    for r in data:
        need(not r['registration'],'registration enabled')
        for f in r['fields']:
            if f['guarded'] is not None:
                need(f['box'] and Decimal(f['guarded'])==Decimal(f['model'])==
                     Decimal(f['source'])==Decimal(f['visible']),'incorrect agreement')
    return out

def manuals():
    data=rows('47/results.jsonl')
    groups=read('47/manifest.json')['groups']
    need(len(groups)==len(data)==8,'missing packet')
    for i,(g,r) in enumerate(zip(groups,data),1):
        truth=[int(p==0) for d in g for p in range(d['pages'])][1:]
        need(r['truth']==truth and r['packet']==i and r['kind']==g[0]['kind'] and
             not r['registration'],'invalid manual record')
    return {d:{method:aggregate([confusion(r['truth'],r[method]) for r in data if d in ('all',r['kind'])])
               for method in ('visual','large_title','combined')} for d in ('all','contracts','productmanuals')}

def followup():
    groups=read('47/extra.json')
    data=rows('47/extra.jsonl')
    need(len(data)==len(groups)==6,'incomplete follow-up')
    for i,(g,r) in enumerate(zip(groups,data),1):
        t=[int(j==0) for d in g for j in range(d['pages'])][1:]
        need(r['packet']==i and r['truth']==t and r['kind']==g[0]['kind'] and not r['registration'],'extra row')
    output={}
    for m in ['before','after']:
        valid=[r for r in data if r[m] is not None]
        score=aggregate([confusion(r['truth'],r[m]) for r in valid]) if valid else {'exact':0}
        output[m]=dict(score,held=len(data)-len(valid),total=len(data))
    return output

if __name__=='__main__':
    print(json.dumps(dict(vlm=vlm(),evidence=evidence(),thread_limit=evidence('45/thread-limit.jsonl'),
                          boundary=boundary(),manuals=manuals(),followup=followup()),
                     indent=2,ensure_ascii=False))
