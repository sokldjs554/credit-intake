"""Replay the 22 benchmark, intervening only on development sets."""
from pathlib import Path
import argparse,json
import numpy as np
import torch

from models.footer import footer_features,parse_footer
from models.recovery import batch_hints
from serving.export_packet import ort_logits
from serving.split_pdf import split_pdf
from tools.recheck_packet import normalized
from tools.check_quant import cpu_session
from tools.demo_split import make_pdf
from tools.field_trial import sha,metrics
from .corpus import manifest,OUT,references

def session(cache):
    graph=cache/'packet11-int8.onnx'
    if sha(graph.read_bytes())!=manifest('11/split.json')['model_sha256']:
        raise ValueError('baseline hash')
    return cpu_session(graph)

def diagnostic(cache,c25):
    torch.set_num_threads(1)
    docs=references(cache,c25)
    model=session(cache/'regen')
    rows=[]
    for before in manifest('22/field-results.json')['rows']:
        group=before['group']
        pages=[im for k in group for im in docs[k][2]]
        truth=[int(i==0) for k in group for i,_ in enumerate(docs[k][2])][1:]
        split,_=split_pdf(make_pdf(pages),model)
        pred=[int(s>=0) for s in split['logits']]
        if pred!=before['int8'] or truth!=before['truth']:
            raise ValueError('old run mismatch')
        aligned=[f'{i+1}/{len(docs[k][2])}' for k in group for i,_ in enumerate(docs[k][2])]
        def intervene(readings):
            x=normalized(pages,range(len(pages))).numpy()
            h=batch_hints(list(zip(readings,readings[1:])),footer_features).numpy()
            return metrics(truth,[int(v>=0) for v in ort_logits(model,x,h)])
        rows.append(dict(group=group,original=metrics(truth,pred),
                         missing=intervene([None]*len(pages)),oracle=intervene(aligned),
                         pages=len(pages),valid=sum(parse_footer(x)!=None for x in split['raw']),
                         exact_number=sum(parse_footer(x)==parse_footer(y) for x,y in zip(split['raw'],aligned)),
                         logit_range=[min(split['logits']),max(split['logits'])]))
    return rows

if __name__=='__main__':
    import sys
    rows=diagnostic(*map(Path,sys.argv[1:]))
    print({k:sum(r[k] for r in rows) for k in ('pages','valid','exact_number')})
    for m in ('original','missing','oracle'):
        print(m,{k:sum(r[m][k] for r in rows) for k in ('tp','fp','fn','tn')})
    (OUT/'diagnostic.json').write_text(json.dumps(rows,indent=2)+'\n')
