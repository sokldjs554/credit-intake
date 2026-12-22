"""No labels, filenames or dataset identifiers enter the inference decision."""
from dataclasses import dataclass
import cv2
import numpy as np
from credit29.reader import sequence_score
from stage35 import select

@dataclass(frozen=True)
class Prediction:
    text:str
    score:float
    calls:int
    reason:str
    support:int
    views:tuple

def valid(s):
    return 2<=len(s)<=8 and s.isascii() and s.isdigit()

def one(net,a):
    text,_,logits,_=net.read(a)
    return text, min(1.,sequence_score(logits,text)) if text else 0.

def padded(gray):
    ink=int(np.percentile(gray,95))
    h=gray.shape[0]
    first=max(1,round(h*.08))
    for b in (first,max(first+1,round(h*.16))):
        yield np.pad(gray,b,constant_values=ink)

def decided(a,b):
    # When b is empty, no new nonempty pair can beat the fallback a.
    return not b or a==b

def voted(reads,reason):
    text,same,score=select(reads)
    if not same:score=reads[0][1]
    return Prediction(text,score,len(reads),reason,sum(t==text and bool(t) for t,_ in reads),
                      tuple(t for t,_ in reads))

def exact(net,gray,early):
    reads=[one(net,gray)]
    for x in padded(gray):
        reads.append(one(net,x))
        if early and len(reads)==2 and decided(reads[0][0],reads[1][0]):break
    return voted(reads,'fixed_after_two' if len(reads)==2 else 'three')

def inspect_crop(gray):
    h,w=gray.shape
    if min(h,w)<3 or gray.size>4_000_000:return None,'extreme_size'
    if int(gray.max())==int(gray.min()):return None,'empty_ink'
    _,ink=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    # Detect long rulings only at the top/bottom, never cut through the middle.
    band=max(1,h//5)
    line=np.flatnonzero((ink>0).mean(1)>.78)
    line=line[(line<band)|(line>=h-band)]
    ink[line]=0
    cols=np.flatnonzero(ink.any(0))
    rows=np.flatnonzero(ink.any(1))
    if len(cols)<2 or len(rows)<2:return None,'empty_ink'
    x,r=int(cols[0]),int(cols[-1])+1
    y,d=int(rows[0]),int(rows[-1])+1
    if len(line):kind='ruling'
    elif (d-y)<h*.57 or (r-x)<w*.55:kind='loose'
    elif (y==0 or d==h or x==0 or r==w):kind='edge'
    else:kind='normal'
    return (line,(x,y,r,d)),kind

def normalize(gray,info):
    line,(x,y,r,d)=info
    paper=int(np.percentile(gray,95))
    a=gray.copy()
    a[line]=paper
    # Preserve all remaining ink including decimal-like marks and leading zeroes.
    a=a[y:d,x:r]
    return np.pad(a,max(1,round(.145*(d-y))),constant_values=paper)

def adaptive(net,gray):
    info,kind=inspect_crop(gray)
    first=one(net,gray)
    reads=[first]
    for a in padded(gray):
        reads.append(one(net,a))
        if len(reads)==2 and decided(first[0],reads[1][0]):break
    p=voted(reads,'fixed_after_two' if len(reads)==2 else 'three')
    if info is None or (valid(p.text) and p.support>=2 and p.score>=.06) or (
            kind not in ('ruling','loose') and valid(p.text) and p.score>=.55):
        return p
    a=normalize(gray,info)
    t,q=one(net,a)
    why='checked'
    if valid(t) and t!=p.text and q>=.42 and (q>p.score or kind in ('ruling','loose') or not valid(p.text)):
        # A conflicting new value needs independent view support, never arithmetic.
        if t not in p.views:
            z,v=one(net,next(padded(a)))
            reads.append((z,v))
            if z!=t or v<.28:why='unconfirmed'
            else:q=min(v,q)
        if why!='unconfirmed':
            return Prediction(t,q,len(reads)+1,'recovered',2,tuple(x for x,_ in reads)+(t,))
    return Prediction(p.text,p.score,len(reads)+1,why,p.support+int(t==p.text and bool(t)),p.views+(t,))

def priority(pred):
    # Relative ranking, not a calibrated error probability. Higher is safer.
    if not valid(pred.text):return -1.
    discount=.65 if pred.reason=='unconfirmed' else .82 if pred.reason=='recovered' else 1.
    return pred.score*discount*(.60 if pred.support<2 and pred.calls>1 else 1.)
