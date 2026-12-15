"""Download only on explicit request. Keep source PDFs outside Git."""
import argparse
import itertools
import hashlib
import json
import urllib.request
from pathlib import Path

import torch
from serving.financial import extract, load, patches, FIELDS

BASE = Path(__file__).resolve().parents[1]/'records/23'


def load_pdf(folder, row, download):
    path = folder/row['key']
    if download and not path.exists():
        with urllib.request.urlopen(row['url'], timeout=60) as resp:
            data = resp.read()
        if hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('source changed: '+row['key'])
        folder.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=row['sha256']:
        raise ValueError('source mismatch: '+row['key'])
    return data


def near(box, x, y):
    x0,y0,x1,y1=box
    return abs((x0+x1)/4-x)<=25 and abs((y0+y1)/4-y)<=10


def score(pred, gold):
    rows = []
    for field,y,amount in zip(FIELDS[1:],gold['y'],gold['values'],strict=True):
        candidates = [r for r in pred['rows'] if r['layout']>=.6 and near(r['box'],gold['x'],y)]
        choice = pred['fields'][field]
        status = 'hold'
        if choice['value'] is not None:
            status = 'correct' if choice['value']==amount and near(choice['box'],gold['x'],y) else 'wrong'
        rows.append(dict(field=field,layout=bool(candidates),
                         role=any(r['label']==field and r['kie']>=.65 for r in candidates),status=status))
    return rows


def trial(args):
    torch.set_num_threads(1)
    docs = [r for r in json.loads((BASE/'sheets.json').read_text()) if r['split']==args.split]
    phases = ('base','tuned')
    models = {(t,p):load(args.weights,t,p) for t in ('layout','kie') for p in phases}
    by_mode = {}
    for a,b in itertools.product(phases,repeat=2):
        results = []
        for doc in docs:
            gray = patches(load_pdf(args.folder,doc,args.download),doc['page'])
            pred = extract(gray,models['layout',a],models['kie',b])
            results.append(dict(key=doc['key'],**pred,score=score(pred,doc)))
        fields = [s for r in results for s in r['score']]
        counts = {k:sum(s['status']==k for s in fields) for k in ['correct','wrong','hold']}
        counts.update({k:sum(s[k] for s in fields) for k in ['layout','role']})
        counts['headers_as_amount']=sum(any(r['layout']>=.6 and near(
            r['box'],d['x'],2*d['y'][0]-d['y'][1]) for r in res['rows'])
            for res,d in zip(results,docs,strict=True))
        counts['exact_docs']=sum(all(s['status']=='correct' for s in r['score']) for r in results)
        by_mode[a+'-'+b] = dict(counts=counts,results=results)
        print(a,b,counts,flush=True)
    args.out.write_text(json.dumps(by_mode,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('split',choices=['dev','evaluation'])
    parser.add_argument('out',type=Path)
    parser.add_argument('--weights',type=Path,default=BASE/'models')
    parser.add_argument('--download',action='store_true')
    trial(parser.parse_args())
