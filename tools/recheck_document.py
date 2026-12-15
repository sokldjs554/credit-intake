"""Replay stage 12 and independently score positions and unique documents."""
import json, math, platform
from hashlib import sha256
import torch
from models import document
from tools.build_document import pack,ROOT
from tools.check_document import check_user,experiment
from tools.checks import fixtures

def require(value, label):
    if not value:
        raise ValueError(label)

def verify_prediction(p):
    scores=p['probability']
    require(len(scores)==5 and all(0<=x<=1 for x in scores) and abs(sum(scores)-1)<1e-5,'invalid probabilities')
    best=max(scores)
    require(p['pred']==(scores.index(best) if best>=.8 else -1),'decision mismatch')
    return scores

def audit(report,data):
    groups=fixtures()[6:]
    require(set(report['conditions'])=={'truth','recorded','missing'},'conditions')
    expected_keys=['correct','wrong','held','broken','unmatched_outputs','exact_packets']
    summary={}
    for key,block in report['conditions'].items():
        c=dict.fromkeys(expected_keys,0)
        docs={}
        require(len(block['rows'])==len(groups),'packet count')
        for i,(g,raw,meta) in enumerate(zip(groups,block['rows'],data['dev']),1):
            truth={(a,b):k for a,b,k in meta['docs']}
            target=list(truth) if key=='truth' else [tuple(x) for x in meta[key]]
            require(i==raw['packet'] and [tuple(t) for t in raw['truth']]==meta['docs'],'incorrect label')
            require([tuple(p['span']) for p in raw['predictions']]==target,'wrong boundary source')
            preds={}
            for p in raw['predictions']:
                verify_prediction(p)
                preds[tuple(p['span'])]=p
            exact=True
            for span,k in truth.items():
                pred=preds.get(span)
                status='broken' if pred is None else 'held' if pred['pred']==-1 else 'correct' if pred['pred']==k else 'wrong'
                c[status]+=1
                exact &= status=='correct'
                doc=g[span[0]-1]['doc']
                entry=docs.setdefault(doc,dict(kind=report['classes'][k],outcomes=[]))
                entry['outcomes'].append(dict(packet=i,span=span,status=status))
            c['unmatched_outputs']+=len(set(preds)-set(truth))
            c['exact_packets']+=int(exact and len(preds)==len(truth))
        require(c==block['counts'] and len(docs)==7,'wrong aggregate')
        summary[key]=dict(counts=c,by_document=docs)
    probes=report['unsupported']['rows']
    require([r['span'] for r in probes]==[[1,1],[2,2],[3,3]],'unknown order')
    for row in probes:
        verify_prediction(row)
    require(report['unsupported']['accepted']==sum(p['pred']!=-1 for p in probes),'unknown count')
    return summary

def main():
    data=pack()
    sub=json.loads((ROOT/'records/12/submission.json').read_text())
    require(sha256((ROOT/'models/document.py').read_bytes()).hexdigest()==sub['source_sha256'],'source mismatch')
    require(sub['inputs']==data['inputs'] and sub['features_sha256']==data['sha256'],'input mismatch')
    require(sub['classes']==data['classes'] and sub['seed']==14 and sub['threshold']==.8,'settings')
    summary=audit(sub,data)
    torch.set_num_threads(1)
    torch.manual_seed(7)
    check_user(vars(document))
    local=experiment(vars(document),data)
    require(len(sub['losses'])==len(local['losses'])==80,'updates')
    loss_delta=max(abs(a-b) for a,b in zip(sub['losses'],local['losses']))
    require(all(math.isfinite(l) for l in sub['losses']) and loss_delta<1e-4,'loss mismatch')
    def predictions(r):
        return [p for name in ['truth','recorded','missing'] for g in r['conditions'][name]['rows']
                for p in g['predictions']]+r['unsupported']['rows']
    left,right=predictions(sub),predictions(local)
    require(len(left)==len(right),'output count')
    diff=max(abs(v-w) for a,b in zip(left,right) for v,w in zip(a['probability'],b['probability']))
    changes=sum(a['pred']!=b['pred'] for a,b in zip(left,right))
    require(diff<1e-4 and not changes,'prediction mismatch')
    local.update(python=platform.python_version(),torch=str(torch.__version__),source_sha256=sub['source_sha256'],
                 inputs=data['inputs'],features_sha256=data['sha256'],classes=data['classes'],synthetic=True,
                 audit=dict(max_abs_loss=loss_delta,max_abs_prob=diff,changed=changes,total=len(left),summary=summary))
    print('recheck',len(left),loss_delta,diff,changes)
    (ROOT/'records/12/recheck.json').write_text(json.dumps(local,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    main()
