"""Update stage 12's linear layer on the development form style, retaining original training data."""
import base64
import json
from hashlib import sha256
from pathlib import Path
import torch
from models import document
from tools.build_document import pack
from tools.evaluate_titles import train_head
from tools.intake_samples import TRAIN, LENGTHS, sample
from tools.recheck_packet import normalized
from serving.split_pdf import render_pages


def adapt(encoder):
    base=train_head()
    data=pack()
    old=data['train']
    x=torch.frombuffer(bytearray(base64.b64decode(data['features'])),dtype=torch.float32).view(-1,512)
    chunks=[x[old['ids']]]
    spans=[(a,b) for a,b,_ in old['docs']]
    targets=[k for a,b,k in old['docs']]
    page=len(chunks[0])+1
    hashes=[]
    for company in TRAIN:
        pdf=sample('normal',company)
        hashes.append(sha256(pdf).hexdigest())
        _,ims=render_pages(pdf)
        with torch.no_grad():
            chunks.append(encoder(normalized(ims,range(len(ims)))))
        for k,(_,size) in enumerate(LENGTHS):
            spans.append((page,page+size-1))
            targets.append(k)
            page+=size
    features=torch.cat(chunks)
    target=torch.tensor(targets)
    head=document.DocumentHead()
    head.load_state_dict(base.state_dict())
    opt=torch.optim.Adam(head.parameters(),lr=.003)
    losses=[document.train_step(head,opt,features,spans,target) for _ in range(80)]
    return base,head.eval(),dict(training_pdfs=hashes,original_documents=len(old['docs']),
                                 added_documents=len(targets)-len(old['docs']),lr=.003,losses=losses,
                                 head_sha256=sha256(b''.join(p.detach().numpy().tobytes()
                                                            for p in head.parameters())).hexdigest())


def save(cache, dest):
    from tools.recheck_packet import network, frozen
    torch.set_num_threads(1)
    enc,_=network(cache,frozen()[0])
    base,head,info=adapt(enc)
    state={key:{k:v.tolist() for k,v in model.state_dict().items()}
           for key,model in [('baseline',base),('adapted',head)]}
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'heads.json').write_text(json.dumps(state,separators=(',',':'))+'\n')
    (dest/'training.json').write_text(json.dumps(info,indent=2)+'\n')


if __name__=='__main__':
    import sys
    save(Path(sys.argv[1]),Path(sys.argv[2]))
