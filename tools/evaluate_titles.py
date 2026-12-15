"""Evaluate a locked model and two OCR policies. No fitting on held-out images."""
import base64, json, csv, platform, subprocess, sys
from hashlib import sha256
from pathlib import Path
import torch, torchvision
from PIL import __version__ as pillow
from models import document,title_review
from tools.recheck_packet import frozen, network, normalized
from tools.prepare_titles import read, KOR
from tools.build_document import pack
from tools.title_forms import ROOT,OUT,CONDITIONS,render,pixels

METHODS=('model','title','joint')

def train_head():
    data=pack()
    buf=base64.b64decode(data['features'])
    assert sha256(buf).hexdigest()==data['sha256']
    train=data['train']
    x=torch.frombuffer(bytearray(buf),dtype=torch.float32).view(-1,512)[train['ids']]
    spans=[(a,b) for a,b,_ in train['docs']]
    y=torch.tensor([k for a,b,k in train['docs']])
    torch.manual_seed(14)
    head=document.DocumentHead()
    opt=torch.optim.Adam(head.parameters(),lr=.005)
    losses=[document.train_step(head,opt,x,spans,y) for _ in range(80)]
    reference=json.loads((ROOT/'records/12/submission.json').read_text())['losses']
    assert max(abs(a-b) for a,b in zip(losses,reference))<1e-4
    return head.eval()

def verdict(target,pred):
    if target<0:return 'rejected' if pred<0 else 'false_accept'
    return 'held' if pred<0 else 'correct' if pred==target else 'wrong'

def summarize(rows):
    return {m:{k:sum(verdict(r['target'],r[m])==k for r in rows)
        for k in ('correct','wrong','held','false_accept','rejected')} for m in METHODS}

def compare(a,b):
    return (a['correct']>=b['correct'] and a['wrong']<=b['wrong'] and
        a['false_accept']<=b['false_accept'] and any(a[k]!=b[k] for k in ['correct','wrong','false_accept']))

def predict(ims,enc,head,folder):
    with torch.inference_mode():
        f=enc(normalized(ims,range(len(ims))))
        z=head(f,[(1,len(ims))])
        p=z.softmax(1)[0].tolist()
        pred=document.decide(z,.8)[0]
    views=[read(ims[0],s,folder) for s in [2,3]]
    texts=[v['text'] for v in views]
    title,why=title_review.title_vote(texts)
    joint,reason=title_review.review(p,texts)
    return dict(probability=p,model=pred,title=title,joint=joint,reason=reason,title_reason=why,views=views)

def evaluate(cache,folder,dest):
    lock=json.loads((OUT/'lock.json').read_text())
    for file,digest in lock.items():
        if sha256((ROOT/file).read_bytes()).hexdigest()!=digest:raise ValueError(file+' changed')
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    docs=json.loads((OUT/'manifest.json').read_text())['documents']
    assert len(docs)==len(set(d['id'] for d in docs))==48
    torch.set_num_threads(1)
    enc,_=network(cache,frozen()[0])
    head=train_head()
    head_hash=sha256(b''.join(p.detach().numpy().tobytes() for p in head.parameters())).hexdigest()
    rows=[]
    for i,doc in enumerate(docs):
        for c in CONDITIONS:
            ims=[render(doc,n,c) for n in range(1,doc['pages']+1)]
            assert [pixels(im) for im in ims]==doc['image_hashes'][c]
            result=predict(ims,enc,head,folder)
            rows.append(dict(doc=doc['id'],group=doc['group'],family=doc['family'],condition=c,
                             target=-1 if c=='conflict' else doc['expected'],**result))
        if i%8==7:print('processed',i+1,flush=True)
    summary={c:summarize([r for r in rows if r['condition']==c]) for c in CONDITIONS}
    families={f:summarize([r for r in rows if r['family']==f and r['condition']=='clean']) for f in 'EFG'}
    passed={k:compare(summary['clean']['joint'],summary['clean'][k]) for k in ['model','title']}
    result=dict(synthetic=True,head_sha256=head_hash,lock_sha256=sha256((OUT/'lock.json').read_bytes()).hexdigest(),
        versions=dict(torch=str(torch.__version__),torchvision=str(torchvision.__version__),python=platform.python_version(),
            pillow=pillow,tesseract=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0]),
        summary=summary,clean_by_family=families,dominates_clean=passed,rows=rows)
    dest.mkdir(parents=True,exist_ok=True)
    content=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    path=dest/'results.json'
    if path.exists() and path.read_text()!=content:raise ValueError('use a different output directory')
    path.write_text(content)
    with (dest/'summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['condition','method','correct','wrong','held','false_accept','rejected'])
        for name,block in list(summary.items())+[('clean_'+k,v) for k,v in families.items()]:
            for k,v in block.items():writer.writerow([name,k,*v.values()])
    print(summary,passed)

if __name__=='__main__':
    evaluate(*map(Path,sys.argv[1:]))
