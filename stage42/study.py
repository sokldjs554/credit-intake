"""Fixed diagnostic, adaptation and review experiment. All raw examples stay in memory."""
from collections import Counter, defaultdict
from copy import deepcopy
from time import perf_counter
import math
import cv2
import numpy as np
import torch
import check as base
import policy37 as ocr
import policy38 as lr
from practice.my_vit import step as vit_step
from vit40 import make_optimizer
from train39 import pack

SEED=42107
REASONS=('tiny','tall','left','top','right','bottom')


def inspect(a):
    _,mask=cv2.threshold(a,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    x,y,w,h=cv2.boundingRect(mask)
    flags=dict(zip(REASONS,(h<6,h>=.6*len(a),x==0,y==0,x+w>=a.shape[1],y+h>=len(a))))
    reason=next((k for k,v in flags.items() if v),'eligible')
    kinds=[k for k,v in flags.items() if v]
    ratio=h/len(a)
    band='height_'+('under60' if ratio<.60 else '60to89' if ratio<.90 else '90plus')
    groups=[band,'edge' if any(list(flags.values())[2:]) else 'inside',
            'ruling' if np.any((mask>0).mean(1)>.78) else 'no_ruling',
            'wide' if a.shape[1]>5*len(a) else 'fits',
            'low_contrast' if np.ptp(a)<70 else 'contrast']
    tight=a[y:y+h,x:x+w] if h>=6 and w>0 else a
    return reason,kinds,groups,tight


def tally(count, good, revised):
    count['n']+=1
    count['before']+=int(good)
    count['after']+=int(revised)
    count['gain']+=int(not good and revised)
    count['loss']+=int(good and not revised)


def diagnose(vit,fp,pages):
    causes,overlap=Counter(),Counter()
    results={k:defaultdict(Counter) for k in ('vit','fp32')}
    for rows in pages:
        for a,y in rows:
            reason,flags,groups,tight=inspect(a)
            causes[reason]+=1
            overlap.update(flags)
            padded=next(ocr.padded(a))
            for key,model in [('vit',vit),('fp32',fp)]:
                raw=model.read(a)[0]
                b=model.read(padded)[0]
                d=raw if tight is a else model.read(tight)[0]
                views=results[key]
                for tag,new in [('pad',b),('tight',d)]:
                    for group in ['all']+groups:
                        tally(views[tag+'_'+group],raw==y,new==y)
                chosen=raw
                if not ocr.decided(raw,b):
                    t=model.read(list(ocr.padded(a))[1])[0]
                    chosen=b if b==t else raw
                    views['original']['third']+=1
                views['original']['hold' if not chosen else 'correct' if chosen==y else 'wrong']+=1
    return dict(first_reason=causes,overlapping=overlap,by_model=results)


def jitter(a,rng):
    # Share the exact same perturbed input between both students. No digit deletion.
    scale=float(rng.uniform(.86,1.14))
    w=max(1,round(a.shape[1]*scale))
    aug=cv2.resize(a,(w,len(a)),interpolation=cv2.INTER_LINEAR)
    if rng.random()<.5:
        aug=np.pad(aug,max(1,round(len(a)*.08)),constant_values=int(np.percentile(aug,95)))
    return aug


def train_pair(cnn,vit,rows):
    if len(rows)<16:raise ValueError('too few training cells')
    torch.manual_seed(SEED)
    rng=np.random.default_rng(SEED)
    first,second=deepcopy(cnn.net).train(),deepcopy(vit.net).train()
    for m in first.modules():
        if isinstance(m,torch.nn.BatchNorm2d):m.eval()
    opts=[torch.optim.AdamW(first.parameters(),lr=.00010,weight_decay=.01),make_optimizer(second)]
    schedules=[torch.optim.lr_scheduler.CosineAnnealingLR(opt,4*math.ceil(len(rows)/32),eta_min=1e-5)
               for opt in opts]
    trace=[]
    lossfn=torch.nn.CTCLoss(blank=0)
    for ep in range(4):
        sums=np.zeros(2)
        ids=rng.permutation(len(rows))
        for start in range(0,len(rows),32):
            batch=[]
            for i in ids[start:start+32]:
                a,y=rows[i]
                if rng.random()<.5:a=jitter(a,rng)
                batch.append((torch.from_numpy(base.eng.transform(a,'original')),
                              torch.tensor([int(ch)+1 for ch in y],dtype=torch.long)))
            x,y,lens=pack(batch)
            opts[0].zero_grad(set_to_none=True)
            z=first(x)
            loss=lossfn(z.log_softmax(-1).transpose(0,1),y,torch.full_like(lens,z.size(1)),lens)
            if not torch.isfinite(loss):raise ValueError('invalid CNN loss')
            loss.backward()
            torch.nn.utils.clip_grad_norm_(first.parameters(),3.,error_if_nonfinite=True)
            opts[0].step()
            lv=vit_step(second,x,y,lens,opts[1],lossfn)
            for sch in schedules:sch.step()
            sums+=np.array([loss.item(),lv.item()])*len(batch)
        trace.append((sums/len(rows)).tolist())
        print('42 · 추가 학습',ep+1,'/ 4 · CNN, ViT CTC',trace[-1],flush=True)
    return [base.eng.Runner(net.eval()) for net in (first,second)],trace


def features(preds):
    # Candidate generation sees neither labels nor page keys.
    out={}
    for text in dict.fromkeys(p.text for p in preds[:2] if ocr.valid(p.text)):
        x=[1.,float(len(text))/8.,float(len(text)==2)]
        for p in preds:
            same=float(p.text==text)
            score=max(1e-5,min(1-1e-5,float(p.score)))
            x.extend([same,score*same,math.log(score/(1-score))*same,
                      p.views.count(text)/len(p.views),float(p.calls==3),score*(1-same)])
        out[text]=x
    return out


def choose(weights,ps):
    values=features(ps)
    if not values:return '',-1.
    text=max(values,key=lambda v:lr.probability(weights,values[v]))
    return text,float(lr.probability(weights,values[text]))


def fit_ranker(nets,pages):
    data=[]
    for page in pages:
        for a,y in page:
            ps=[ocr.exact(net,a,True) for net in nets]
            data.extend((row,v==y) for v,row in features(ps).items())
    if len({ok for _,ok in data})!=2:raise ValueError('ranker needs both outcomes')
    return lr.fit(data,len(data[0][0]),2.).tolist()


def policy(rows,cut=None,budget=False):
    # (score, valid numeric text, exact match). Rank ties by arrival order only in batch review.
    n=len(rows)
    limit=n*55//200
    if budget:
        ordered=sorted(range(n),key=lambda i:(not rows[i][1],-rows[i][0],i))
        keep=[i for i in ordered[:n-limit] if rows[i][1]]
    else:
        keep=[i for i,(v,valid,_) in enumerate(rows) if valid and cut is not None and v>cut]
    accepted=len(keep)
    correct=sum(int(rows[i][2]) for i in keep)
    wrong=accepted-correct
    return dict(n=n,correct=correct,wrong=wrong,hold=n-accepted,
                risk=wrong/accepted if accepted else None,hold_rate=(n-accepted)/n if n else None,
                limits_met=bool(accepted and wrong*100<=accepted and n-accepted<=limit))


def lock_cut(rows):
    # Never split a tied block at the threshold.
    scores=sorted({s for s,valid,_ in rows if valid})
    if not scores:return None
    for threshold in [-1.]+scores:
        if policy(rows,threshold)['limits_met']:return threshold
    return None


def get_queue(nets,weights,pages):
    rows=[]
    for page in pages:
        for a,y in page:
            value,q=choose(weights,[ocr.exact(m,a,True) for m in nets])
            rows.append((q,bool(value),value==y))
    return rows


def interval(deltas):
    if len(deltas)<2:return None
    g=np.random.default_rng(SEED)
    samples=np.asarray(deltas,dtype=float)
    counts=g.integers(0,len(deltas),size=(2000,len(deltas)))
    v=samples[counts].sum(axis=1)
    return np.percentile(100*v[:,1]/v[:,0],[2.5,97.5]).tolist()


@torch.inference_mode()
def evaluate(nets,old_vit,weights,old_rule,cut,pages):
    keys=['fp32','cnn_more','vit_more','vit','ranked']
    counts={k:Counter() for k in keys}
    queues={'fp32':[],'cnn_more':[],'ranked':[]}
    moves={k:Counter() for k in ('vit_more','cnn_more','ranked')}
    paired={k:[] for k in moves}
    times=defaultdict(list)
    for page in pages:
        changes=Counter()
        for a,y in page:
            preds=[]
            for key,model in zip(keys[:4],[*nets,old_vit],strict=True):
                start=perf_counter()
                preds.append(ocr.exact(model,a,True))
                times[key].append((perf_counter()-start)*1000)
            start=perf_counter()
            val,q=choose(weights,preds[:3])
            times['ranked'].append((perf_counter()-start)*1000+sum(times[k][-1] for k in keys[:3]))
            texts=dict(zip(keys,[p.text for p in preds]+[val],strict=True))
            for k,text in texts.items():
                counts[k]['correct' if text==y else 'wrong' if text else 'hold']+=1
                counts[k]['edits']+=int(base.c.edits(y,text))
                counts[k]['chars']+=len(y)
            for k in moves:
                source='vit' if k=='vit_more' else 'fp32'
                good=texts[source]==y
                tally(moves[k],good,texts[k]==y)
                changes[k]+=int(texts[k]==y)-int(good)
            queues['fp32'].append((float(base.risk40.confidence(old_rule,preds[0])),
                                   ocr.valid(texts['fp32']),texts['fp32']==y))
            # Ablation only. Transfer the old score unchanged to the updated CNN.
            queues['cnn_more'].append((float(base.risk40.confidence(old_rule,preds[1])),
                                       ocr.valid(texts['cnn_more']),texts['cnn_more']==y))
            queues['ranked'].append((q,ocr.valid(val),val==y))
        for k in moves:paired[k].append((len(page),changes[k]))
    for k,stat in counts.items():
        stat.update({'correct':0,'wrong':0,'hold':0})
        stat['cer']=stat['edits']/stat['chars']
        stat['p50_p95_ms']=np.percentile(times[k],[50,95]).tolist()
    report={}
    for name,rows in queues.items():
        fixed=old_rule['cut'] if name!='ranked' else cut
        good=sum(int(valid and correct) for _,valid,correct in rows)
        valid_count=sum(int(valid) for _,valid,_ in rows)
        ceiling=min(good*100//99,valid_count)
        cal=lr.calibration([v if valid else 0. for v,valid,_ in rows],
                           ['correct' if valid and ok else 'wrong' for _,valid,ok in rows])
        report[name]=dict(budget=policy(rows,budget=True),fixed=policy(rows,fixed),calibration=cal,
                          min_holds_oracle=len(rows)-ceiling if ceiling else None)
    return dict(pages=len(pages),n=len(queues['fp32']),raw=counts,review=report,paired=moves,
                delta_pp_ci95={k:interval(v) for k,v in paired.items()})
