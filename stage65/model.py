"""Shared page ViT, lexical cues and a packet-level bidirectional GRU."""
import re
import numpy as np
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence
from stage64.model import VisionTransformer, pair_text, ink

FORM=re.compile(r'(?:별지|서식|붙임|별첨|양식|첨부)[제호.:(_-]*(\d+(?:-\d+)?)|제(\d+)호서식')
BACK=re.compile(r'뒷면|이면작성|뒤쪽|다음쪽|계속작성|계속기재')
TITLE=re.compile(r'신청서(?!류)|청구서|동의서|계획서|각서|확약서|확인서|서약서|위임장|신고서|보고서|현황서|내역서|요청서|계약서|약정서|승낙서|체크리스트')
CONT=re.compile(r'^[^가-힣0-9]{0,4}(?:제?[2-9][.)조]|[가-하][.]|구비서류|현장사진|작성요령|사업운영실태|세부내용|유의사항|구분|단위)')
CLOSE=re.compile(r'귀하|귀중|서명|날인|인감|직인')


def ordinal(s):
    m=FORM.search(s[:22])
    return (m.group(1) or m.group(2)) if m else ''


def cues(a,b):
    x,y=ordinal(a),ordinal(b)
    back=bool(BACK.search(b[:20])) and '앞면' not in b[:20]
    title=bool(TITLE.search(b[:48]))
    return [bool(x),bool(y),bool(x and y and x!=y),bool(x and x==y),
            back, '앞면' in a[:30],bool(CONT.search(b)),title,
            bool(TITLE.search(a[:48])),bool(CLOSE.search(a[-100:])),
            bool(CLOSE.search(b[-100:])), '개인정보' in b[:35],
            '첨부' in b[:15], '제출' in b[:24], '앞면' in b[:25],
            bool(re.search('제[2-9]조|[2-9]쪽',b[:35]))]


def inputs(images,text):
    if len(images)!=len(text) or not 2<=len(text)<=20:
        raise ValueError('page sequence')
    features=[]
    for a,b in zip(text,text[1:]):
        features.append(np.concatenate([pair_text(a,b),np.array(cues(a,b),np.float32)*2]))
    return ink(images),torch.from_numpy(np.stack(features))


class Sequence(nn.Module):
    def __init__(self,context=True):
        super().__init__()
        self.vision=VisionTransformer()
        self.proj=nn.Sequential(nn.Linear(len(pair_text('',''))+16+96,64),
                                nn.LayerNorm(64),nn.GELU(),nn.Dropout(.2))
        self.gru=nn.GRU(64,24,batch_first=True,bidirectional=True) if context else None
        self.out=nn.Linear(112 if context else 64,1)

    def forward(self,images,text,lengths):
        # images are a flat concatenation. Gather only intra-packet neighbours.
        b,t,_=text.shape
        pos=torch.arange(t,device=text.device)
        valid=pos[None,:]<lengths[:,None]
        start=(lengths+1).cumsum(0)-lengths-1
        ids=(start[:,None]+pos[None,:])[valid]
        pages=self.vision(images)
        a,c=pages[ids],pages[ids+1]
        h=self.proj(torch.cat([text[valid],a,c,(a-c).abs()],dim=1))
        if self.gru is not None:
            padded=h.new_zeros((b,t,64))
            padded[valid]=h
            packed=pack_padded_sequence(padded,lengths.cpu(),batch_first=True,enforce_sorted=False)
            seq,_=self.gru(packed)
            z,_=pad_packed_sequence(seq,batch_first=True,total_length=t)
            h=torch.cat([h,z[valid]],dim=-1)
        return self.out(h).flatten()
