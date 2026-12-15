"""Review-only comparison on fixed excerpts of domestic financial reports."""
import argparse
import json
from pathlib import Path
from contextlib import closing

import numpy as np
from PIL import ImageOps, Image
import pypdfium2 as pdfium
from tools.finance_trial import load_pdf, BASE
from tools.field_trial import metrics, sha
from tools.check_quant import cpu_session
from tools.demo_split import make_pdf
from serving.split_pdf import split_pdf


def render(data,n):
    pages = []
    with closing(pdfium.PdfDocument(data)) as pdf:
        for i in range(n):
            with closing(pdf[i]) as p, closing(p.render(scale=1)) as b:
                pages.append(ImageOps.pad(b.to_pil().convert('RGB'),(336,470),
                                          method=Image.Resampling.LANCZOS,color='white'))
    return pages


def vector(page):
    parts = np.asarray(page.resize((48,64)),dtype=np.float32).flatten()
    parts -= parts.mean()
    return parts/max(1.,float(np.linalg.norm(parts)))


def evaluate(args):
    spec = json.loads((BASE/'packets.json').read_text())
    docs = {r['key']:render(load_pdf(args.folder,r,args.download),r['pages']) for r in spec['files']}
    bank = [(vector(p),int(i==0)) for key in spec['refs'] for i,p in enumerate(docs[key])]
    graph = args.cache/'packet11-int8.onnx'
    assert sha(graph.read_bytes()) == json.loads((BASE.parent/'11/split.json').read_text())['model_sha256']
    session = cpu_session(graph)
    results = []
    for group in spec['groups']:
        pages = [p for key in group for p in docs[key]]
        truth = [int(i==0) for k in group for i in range(len(docs[k]))][1:]
        split,_ = split_pdf(make_pdf(pages),session)
        pred = [int(s>=0) for s in split['logits']]
        aligned = []
        for p in pages[1:]:
            v = vector(p)
            aligned.append(max(bank,key=lambda entry:float(entry[0]@v))[1])
        results.append(dict(group=group,truth=truth,int8=pred,gate=split['status'],cover=aligned,
                            int8_score=metrics(truth,pred),cover_score=metrics(truth,aligned)))
    args.out.write_text(json.dumps(results,indent=2)+'\n')
    for name in ('int8','cover'):
        print(name, {k:sum(r[name+'_score'][k] for r in results) for k in ('tp','fp','fn','tn')},
              'exact',sum(r['truth']==r[name] for r in results))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    for key in ('folder','cache','out'):
        parser.add_argument(key,type=Path)
    parser.add_argument('--download',action='store_true')
    evaluate(parser.parse_args())
