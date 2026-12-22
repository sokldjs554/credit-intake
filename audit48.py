"""Recount immutable, non-sensitive logs using only the Python standard library."""
from collections import Counter
from pathlib import Path
from statistics import median
from math import ceil
import json
import sys

ROOT = Path(__file__).resolve().parent / 'records'
def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def iou(x,y):
    l,t,r,b=x
    u,v,w,z=y
    overlap=max(0,min(w,r)-max(l,u))*max(0,min(z,b)-max(t,v))
    union=(r-l)*(b-t)+(w-u)*(z-v)-overlap
    return overlap/union if union>0 else 0

def duration(ms):
    if not ms:
        return None
    return [round(median(ms),2),sorted(ms)[ceil(.95*len(ms))-1]]

def score(spec,rows):
    stats=Counter()
    ms=[]
    infer=[]
    failures=[]
    for row in rows:
        if row['registration'] or row['state']!='review_only':
            raise ValueError('registration')
        keys=spec['packets'][row['packet']-1]
        ref=spec['documents']
        docs=row['documents']
        start=1
        truth={}
        for k in keys:
            end=start+ref[k]['pages']-1
            truth[(start,end)]=k
            start=end+1
        if start!=row['pages']+1:
            raise ValueError('page count')
        stats.update(pages=row['pages'],documents=len(keys),packets=1)
        ms.append(row['ms'])
        gold={a for a,_ in truth}-{1}
        for label,bounds in [('title',row['title_starts']),('cut',[d['start'] for d in docs])]:
            guess=set(bounds)-{1}
            stats[label+'_tp']+=len(guess&gold)
            stats[label+'_fp']+=len(guess-gold)
            stats[label+'_fn']+=len(gold-guess)
            stats[label+'_exact']+=int(guess==gold)
        matched={}
        for d in docs:
            if d['vlm_ms'] is not None:
                infer.append(d['vlm_ms'])
            k=truth.get((d['start'],d['end']))
            if k and d['kind']==ref[k]['kind'] and k not in matched:
                matched[k]=d
            else:
                stats['extra_wrong']+=sum(r['value'] is not None for r in d['fields'])
        stats['kind_exact']+=len(matched)
        complete=len(docs)==len(keys)
        for k in keys:
            expected=ref[k]
            d=matched.get(k,{})
            correct=0
            fields=d.get('fields') or [{} for _ in range(3)]
            names=(['outstanding','revolving','nonrevolving'] if expected['kind']=='g19' else
                   ['reserve_bank_credit','securities_held_outright','treasuries'])
            for j,(field,v,b,name) in enumerate(zip(fields,expected['values'],expected['boxes'],names,strict=True)):
                a=field.get('value')
                good=(d.get('page')==d.get('start',0)+expected['table']-1 and
                      field.get('name')==name and bool(field.get('box')) and iou(b,field['box'])>=.5)
                stats['located']+=int(good)
                stats['image_raw_correct']+=int(good and field.get('ocr')==v)
                stats['image_raw_hold']+=int(field.get('ocr') is None)
                stats['vlm_filled']+=int(field.get('vlm') is not None)
                stats['vlm_raw_correct']+=int(good and field.get('vlm')==v)
                stats['second_ocr']+=int('retry' in field)
                if a is None:
                    stats['hold']+=1
                elif good and a==v:
                    stats['correct']+=1
                    correct+=1
                else:
                    stats['wrong']+=1
                if a is None or a!=v or not good:
                    failures.append([k,j+1,field.get('reason',d.get('reason','segment'))])
            stats['three']+=int(correct==3)
            complete &= correct==3
        stats['complete_packets']+=int(complete)
    return dict(counts={**dict.fromkeys(['correct','wrong','hold','extra_wrong'],0),**stats},
                calls=len(infer),pdf_ms=duration(ms),vlm_ms=duration(infer),failures=failures)

def trial(extra,folder):
    path=ROOT/('49/extra.json' if extra else '48/plan.json')
    spec=read(path)
    keys=sum(spec['packets'],[])
    if len(keys)!=len(set(keys)) or len(keys)!=len({spec['documents'][k]['sha256'] for k in keys}):
        raise ValueError('duplicate')
    files=['49/stress.jsonl'] if extra else ['48/ocr.jsonl','49/vlm.jsonl']
    items=[json.loads(s) for name in files for s in (folder/name).read_text().splitlines()]
    modes=['ocr','standard','retry','select','all'] if extra else ['ocr','select','all']
    if len(items)!=len(modes)*(len(spec['packets'])+int(not extra)):
        raise ValueError('unexpected rows')
    inputs={}
    report={}
    for mode in modes:
        group=[r for r in items if r['mode']==mode]
        rows=[r for r in group if not r['masked']]
        if [r['packet'] for r in rows]!=list(range(1,len(spec['packets'])+1)):
            raise ValueError('missing or duplicate run')
        for r in rows:
            raw=[(d['start'],d['end'],d['kind'],f['name'],f['box'],f['ocr'],f['native'])
                 for d in r['documents'] for f in d['fields']]
            key=(r['packet'],mode=='standard')
            if inputs.setdefault(key,raw)!=raw:
                raise ValueError('OCR or location differs between comparable runs')
            for d in r['documents']:
                need=mode=='all' or (mode=='select' and any(
                    f['ink'] and f['ocr']!=f['native'] for f in d['fields']))
                if d['fields'] and need!=(d['vlm_ms'] is not None):
                    raise ValueError('routing mismatch')
        report[mode]=score(spec,rows)
        masks=[r for r in group if r['masked']]
        if [r['packet'] for r in masks]!=([] if extra else [1]):
            raise ValueError('masked run')
        if masks:
            fields=[f for d in masks[0]['documents'] for f in d['fields']]
            report[mode]['mask']=[len(fields),sum(f['value'] is not None for f in fields),
                                  sum(f.get('vlm') is not None for f in fields)]
    return report

def controls(data):
    stats=Counter()
    if len(data)!=6:
        raise ValueError('missing control')
    for d in data:
        gold=set(d['truth'][1:])
        pred=set(d['stage471'][1:])
        stats.update(tp=len(gold&pred),fp=len(pred-gold),fn=len(gold-pred),exact=int(gold==pred),
                     clean_flags=len(d['clean_flags']),
                     held=int(d['guard']['state']=='review_packet' and
                              d['guard']['check_pages']==[d['raster_page']]))
    return dict(stats)

def load_test(data):
    report={}
    for n in (1,2,4):
        rows=[r for r in data['load'] if r['concurrency']==n]
        if len(rows)!=12 or any(r['status']!=201 or not r['match'] for r in rows):
            raise ValueError('bad load check')
        run=data['groups'][str(n)]
        report[str(n)]=dict(http_ms=duration([r['ms'] for r in rows]),
                            packets_per_second=round(len(rows)/run['seconds'],3),
                            peak_tree_mib=run['peak_tree_mib'])
    expected=dict(malformed=422,empty=413,simultaneous=[201,409],changed_input=409,dropped=True,
                  retry=200,deadline=504,retry_slow=201,busy=503,retry_full=201,restart=200,
                  committed=46,invalid_writes=0)
    if data['codes']!=expected or data['checks']!=dict.fromkeys(expected,True):
        raise ValueError('fault check')
    return dict(levels=report,checks=len(data['checks']))

if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT
    summary=dict(standard=trial(False,folder),stress=trial(True,folder),
                 controls=controls(read(folder/'48/controls.json')),
                 service=load_test(read(folder/'50/service.json')))
    if (folder/'50/repeat.json').is_file():
        summary['repeat']=load_test(read(folder/'50/repeat.json'))
    print(json.dumps(summary,indent=2))
