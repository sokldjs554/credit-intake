"""Frozen evaluation using only rendered pixels and real OCR at inference."""
import argparse,json
from pathlib import Path
from hashlib import sha256
from statistics import mean
from collections import Counter
import torch
from tools.unseen_forms import ROOT,OUT,render,printed
from tools.prepare_recovery import candidates
from tools.prepare_footer import ocr
from tools.recheck_recovery import replay
from tools.check_train import load_backbone,WEIGHTS_SHA
from models.boundary import BoundaryNet
from data.page_dataset import page_tensor
from models.recovery import choose_number,batch_hints
from models.footer import parse_footer,footer_features
from evaluation.audit import packet_exact,paired_change,passes_gate
from evaluation.review import score,select_review
from data.pairs import make_pairs

MANIFEST='14c207a42b414aa7789c58ee7429c8cb8566dd12504170233479f12fb67e8090'
MODES=['fixed','search','fixed_drop','search_drop']


def assess(rows,pred):
    assert len(rows)==len(pred)==198
    packets=packet_exact([(p,i,t,z) for (p,i,a,b,t,k),z in zip(rows,pred)])
    valid=[(p,i,k,z) for (p,i,a,b,t,k),z in zip(rows,pred) if z is not None]
    report=score(valid)
    report.update(exact_packets=sum(packets.values()),deferred=len(rows)-len(valid))
    tp=sum(k!='continue' and y==1 for p,i,k,y in valid)
    report['f1']=None if report['deferred'] else 2*tp/max(1,2*tp+sum(report[k] for k in ('missed_same','missed_cross','false_splits')))
    return dict(metrics=report,exact=packets)


def grade(rows,logits):
    assert torch.isfinite(logits).all() and logits.shape==(198,)
    z=logits.tolist()
    picks=select_review([(p,i,v) for (p,i,*_),v in zip(rows,z)])
    assert len(picks)==19
    pred=[int(v>=0) for v in z]
    oracle=[t if (p,i) in picks else v for (p,i,a,b,t,k),v in zip(rows,pred)]
    return dict(logits=z,selected=picks,before=assess(rows,pred),review=assess(rows,oracle))


@torch.no_grad()
def evaluate(manifest,condition,encoder,heads,cache,fixed_cache):
    pages=sum(manifest['packets'],[])
    keys=[p['key'] for p in pages]
    tensors=[]
    evidence={}
    fixed={}
    search={}
    for p in pages:
        key=p['key']
        image=render(p,condition)
        assert sha256(image.tobytes()).hexdigest()==manifest['hashes'][key][condition]
        crop=sha256(image.crop((250,421,332,459)).tobytes()).hexdigest()
        if crop not in fixed_cache:fixed_cache[crop]=ocr(image)
        fixed[key]=fixed_cache[crop]
        regions=candidates(image,cache)
        readings=[fixed[key]]+[s for r in regions for s in r['raw']]
        search[key]=choose_number(readings,parse_footer)
        evidence[key]=dict(fixed=fixed[key],regions=regions,chosen=search[key])
        tensors.append(page_tensor(image))
    stack=torch.stack(tensors)
    norm=(stack-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    vectors=dict(zip(keys,torch.cat([encoder(part) for part in norm.split(8)])))
    rows=[(g[0]['packet'],i,*r) for g in manifest['packets'] for i,r in enumerate(make_pairs(g),2)]
    assert len(rows)==len(set((r[2],r[3]) for r in rows))==198
    views=torch.stack([torch.stack([vectors[a],vectors[b]]) for p,i,a,b,t,k in rows])
    result=dict(rows=rows,evidence=evidence,ocr={},runs={},means={},gate={})
    for label,texts in [('fixed',fixed),('search',search)]:
        parsed={k:parse_footer(v) for k,v in texts.items()}
        counts=Counter()
        for p in pages:
            value=parsed[p['key']]
            if printed(p,condition):
                status='missed' if value is None else ('correct' if value==(p['ordinal'],p['total']) else 'wrong')
            else:status='spurious' if value else 'blank'
            counts[status]+=1
        rule=[None if parsed[b] is None else int(parsed[b][0]==1) for p,i,a,b,t,k in rows]
        result['ocr'][label]=dict(counts=dict(counts),rule=assess(rows,rule))
        hints=batch_hints([(texts[a],texts[b]) for p,i,a,b,t,k in rows],footer_features)
        for (seed,masked),model in heads.items():
            name=label+('_drop' if masked else '')
            result['runs'].setdefault(str(seed),{})[name]=grade(rows,model(views,hints))
    for mode in MODES:
        means={}
        for stage in ['before','review']:
            stats=[]
            for run in result['runs'].values():
                record=run[mode][stage]
                record['change']=paired_change(run['fixed'][stage]['exact'],record['exact'])
                stats.append(record['metrics'])
            means[stage]={k:mean(r[k] for r in stats) for k in stats[0]}
        result['means'][mode]=means
        result['gate'][mode]=passes_gate(result['means']['fixed']['review'],means['review'])
    return result


def main(path):
    raw=(OUT/'manifest.json').read_bytes()
    assert sha256(raw).hexdigest()==MANIFEST
    manifest=json.loads(raw)
    summary,heads=replay()
    hashes=json.loads((ROOT/'records/09/recheck.json').read_text())['head_sha256']
    assert summary['head_sha256']==hashes
    torch.set_num_threads(2)
    encoder=BoundaryNet().encoder.eval()
    encoder.load_state_dict(load_backbone(path),strict=True)
    cache,fcache={},{}
    data=dict(manifest=MANIFEST,weights=WEIGHTS_SHA,heads=hashes,synthetic=True,conditions={})
    for c in manifest['conditions']:
        print('Processing',c,flush=True)
        data['conditions'][c]=evaluate(manifest,c,encoder,heads,cache,fcache)
    data['accepted']={m:all(d['gate'][m] for d in data['conditions'].values()) for m in MODES[1:]}
    (OUT/'results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    for c,d in data['conditions'].items():
        print(c,d['gate'],[o['counts'] for o in d['ocr'].values()])
        for mode,value in d['means'].items():
            print(mode,[[round(d[k],2) for k in ['missed_same','missed_cross','false_splits','exact_packets','f1']] for d in value.values()])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--weights',type=Path,default=ROOT/'resnet18-f37072fd.pth')
    main(p.parse_args().weights)
