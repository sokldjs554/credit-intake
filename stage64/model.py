"""Small page encoders trained from scratch with the same ordered-pair head."""
import re
import zlib

import numpy as np
import torch
from torch import nn

PATTERNS = [re.compile(x) for x in (
    '신청서|청구서|신고서', '계약서|약정서|합의서', '동의서|개인정보|신용정보',
    '별지|별표|서식|양식|붙임|첨부|별첨', '확약서|확인서|각서|서약서|증명서',
    '귀중|귀하|수신|제출용', '성명|업체명|법인명|주민등록|사업자등록|대표자',
    '사업계획|사업현황|자금계획|보고서', '신규|재발급|수입인지|인지세',
    '제1조|1[.)]', '^제[2-9]|^[2-9][.)]|^부칙', '제공|조회|수집|활용',
    '뒷면|이면|뒤쪽|작성요령|작성방법|유의사항', '사본|고객용|보관용',
    '약관|설명서|안내문', '월일|년월|서명|날인|인감',
    '대출|융자|여신|금융|담보', '채권|계약의표시|약정서상|기설정|다음약정',
    '청구내용|청구금액|피보험자', '제출서류|구비서류|목록',
)]
HASH = 96


def heading(text):
    t = text[:100]
    x = np.zeros(len(PATTERNS)*2+HASH, np.float32)
    for j, pattern in enumerate(PATTERNS):
        m = pattern.search(t)
        if m:
            x[2*j:2*j+2] = (1, m.start()<18)
    for i in range(min(46,len(t)-1)):
        x[-1-zlib.crc32(t[i:i+2].encode())%HASH] += .22
    return x


def pair_text(a,b):
    x,y = a[:60],b[:60]
    p,q = set(zip(x,x[1:])),set(zip(y,y[1:]))
    repeated = len(x)>=6 and x[:6]==y[:6]
    s = [len(p&q)/max(len(p|q),1), repeated, len(x)/60, len(y)/60,
         bool(re.search(r'(서명|날인|귀하|귀중)', a[-70:])), not x, not y,
         bool(re.match(r'^[^가-힣]{0,4}(?:제[2-9]|[2-9][.)])',y))]
    return np.concatenate((heading(a),heading(b),np.array(s,np.float32)))


class Conv(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(nn.Conv2d(1,8,5,2,2), nn.GELU(),
            nn.Conv2d(8,16,3,2,1), nn.GELU(), nn.Conv2d(16,16,3,2,1),
            nn.GELU(), nn.AdaptiveAvgPool2d((4,2)), nn.Flatten(), nn.Linear(128,32),
            nn.LayerNorm(32))

    def forward(self,x):
        return self.layers(x)


class VisionTransformer(nn.Module):
    def __init__(self):
        super().__init__()
        self.patch = nn.Conv2d(1,32,16,16)
        self.pos = nn.Parameter(torch.randn(1,20,32)*.08)
        self.block = nn.TransformerEncoderLayer(32,4,64,.1,'gelu',batch_first=True,
                                                norm_first=True)
        self.out = nn.Sequential(nn.Linear(64,32),nn.LayerNorm(32))

    def forward(self,x):
        patches = self.patch(x).flatten(2).transpose(1,2)
        x = self.block(patches+self.pos)
        return self.out(torch.cat((x.mean(1),x[:,:4].mean(1)),dim=1))


class Boundary(nn.Module):
    def __init__(self, mode):
        super().__init__()
        if mode not in ('cnn','vit','text','cnn_text','vit_text','fusion'):
            raise ValueError(mode)
        self.encoders = nn.ModuleList()
        if 'cnn' in mode or mode=='fusion':
            self.encoders.append(Conv())
        if 'vit' in mode or mode=='fusion':
            self.encoders.append(VisionTransformer())
        self.text = 'text' in mode or mode=='fusion'
        size = 96*len(self.encoders)+(len(pair_text('','')) if self.text else 0)
        self.head = nn.Sequential(nn.Linear(size,64),nn.GELU(),nn.Dropout(.20),
                                  nn.Linear(64,1))

    def forward(self, images, text):
        parts = [text] if self.text else []
        for encoder in self.encoders:
            a,b = encoder(images.flatten(0,1)).view(-1,2,32).unbind(1)
            parts.extend((a,b,(a-b).abs()))
        return self.head(torch.cat(parts,dim=1)).squeeze(1)


def ink(images):
    return (255-torch.as_tensor(images,dtype=torch.float32)).unsqueeze(-3)/68
