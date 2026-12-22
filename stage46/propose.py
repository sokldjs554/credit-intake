"""Review-only fallback when synthetic page-counter cues are unavailable."""
import re

import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F
import torchvision

from tools.check_train import load_backbone
from tools.recheck_packet import normalized
from serving.domestic import ocr,classify,compact
from models.footer import parse_footer

# No institution, file IDs, page counts or expected number of documents.
EXTRA = re.compile('신고서|확인서|진술서|문진표|위임장|동의서|청구서|요청서|신청서|의뢰서|신고변경|보고서|약정서|양식|계약서|체크리스트|지시서')

def title_features(im):
    band=im.crop((0,0,im.width,round(im.height*.20))).convert('L')
    raw=ocr(band.resize((1320,round(1320*band.height/band.width)),Image.Resampling.LANCZOS))
    traditional=classify(raw) is not None
    extended=EXTRA.search(compact(raw)[:46]) is not None
    # A page index >1 at the top is negative evidence, not a count of original pages.
    continued=bool(re.search(r'\bpage\s*[2-9]\b',raw[:170],re.I))
    return int(traditional),int(extended),int(continued)

def weighted_vote(labels,weights):
    # Use one accumulator type for both sums. A unanimous vote cannot exceed one.
    w=np.asarray(weights,dtype=np.float64)
    if not np.isfinite(w).all() or (w<0).any() or (w.sum(1)<=0).any():
        raise ValueError('invalid weights')
    return ((labels*w).sum(1)/w.sum(1)).tolist()

class Index:
    """Labeled reference retrieval with a frozen encoder. No updates or query insertion."""
    def __init__(self,cache,reference):
        backbone=torchvision.models.resnet18(weights=None)
        backbone.fc=torch.nn.Identity()
        backbone.load_state_dict(load_backbone(cache/'resnet18-f37072fd.pth'),strict=True)
        self.net=backbone.eval()
        pages=[p for _,_,images in reference.values() for p in images]
        self.labels=np.array([int(i==0) for _,_,images in reference.values() for i in range(len(images))])
        self.keys=self.embed(pages)

    @torch.inference_mode()
    def embed(self,pages):
        chunks=[]
        for start in range(0,len(pages),12):
            group=pages[start:start+12]
            heads=[im.crop((0,0,im.width,int(.28*im.height))).resize((224,224)) for im in group]
            x=normalized(group+heads,range(2*len(group)))
            full,top=F.normalize(self.net(x)).chunk(2)
            chunks.append(torch.cat([full*(.35**.5),top*(.65**.5)],dim=1).numpy())
        return np.concatenate(chunks)

    def score(self,pages):
        sim=self.embed(pages) @ self.keys.T
        idx=np.argsort(-sim,axis=1,kind='stable')[:,:5]
        vals=np.take_along_axis(sim,idx,axis=1)
        weights=np.exp((vals-vals[:,:1])/.032)
        return weighted_vote(self.labels[idx],weights)

def choose(score,features,left,right):
    if not 0<=score<=1:
        raise ValueError('invalid retrieval score')
    normal,expanded,continued=features
    if left and right:
        if right[0]==1 and left[0]==left[1]:
            return 1,'page_reset'
        if right==(left[0]+1,left[1]):
            return 0,'counter_continues'
    if continued:
        return 0,'header_continues'
    if normal or (expanded and score>=.2):
        return 1,'title'
    return int(score>=.5),'visual'

def decisions(index,pages,readings):
    if not 1<=len(pages)<=20 or len(pages)!=len(readings):
        raise ValueError('invalid packet')
    scores=index.score(pages)[1:]
    features=[title_features(p) for p in pages[1:]]
    numbers=[parse_footer(s) for s in readings]
    votes=[choose(v,f,l,r) for v,f,l,r in zip(scores,features,numbers[:-1],numbers[1:],strict=True)]
    return dict(title=[f[0] for f in features],visual=[int(s>=.5) for s in scores],
                combined=[v for v,_ in votes],reasons=[r for _,r in votes],
                scores=[round(s,5) for s in scores],registration=False)

def ranges(bits):
    if any(x not in (0,1) for x in bits):
        raise ValueError('invalid bit')
    starts=[1]+[i for i,v in enumerate(bits,2) if v]+[len(bits)+2]
    return list(zip(starts, [v-1 for v in starts[1:]]))

def propose_pdf(data,session,index):
    """Accept a normalized image packet only. No network or persistence."""
    from serving.split_pdf import render_pages,split_pdf
    original,_=split_pdf(data,session)
    _,images=render_pages(data)
    result=decisions(index,images,original['raw'])
    return dict(result,baseline=[int(x>=0) for x in original['logits']],
                proposed_ranges=ranges(result['combined']),status='review')
