"""Use page geometry and native headings only. No document identity or gold features."""
import re
from os.path import commonprefix
import fitz
import numpy as np
from PIL import Image
from stage62.policy import normalize
from stage68.policy import LABEL, BLOCK, CONT

EXTRA=re.compile('인력사항|협약주요사항|명단|조직도|실적현황|기업현황|위임장|제안서|요약서|개인정보.{0,12}동의')
FORM=re.compile(r'(?:붙임|별첨|양식|서식|별지|첨부)[제호\W_]{0,5}[0-9]')
BACK=re.compile(r'뒤쪽|뒷면|뒤면|제[2-9]쪽|[2-9]/[2-9](?![0-9])')
SIGN=re.compile(r'귀하|귀중|서명또는인|\(인\)|\(서명\)')

def heading(s,others):
    # Never consume differing form numbers or discard the original signal.
    n=max((len(commonprefix([s[:100],t[:100]])) for t in others),default=0)
    match=FORM.search(s[:140])
    if match and match.start()>=8 and n>=match.start()-3:
        return s[match.start():],True
    return s,False

def pages(pdf):
    result=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for p in doc:
            w,h=p.rect.width,p.rect.height
            scale=min(288/w,400/h)
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
            arr=Image.frombytes('L',(pix.width,pix.height),pix.samples).resize((64,80),Image.Resampling.BOX)
            result.append(describe(p,arr,normalize(p.get_text(sort=True))))
    return result

def describe(p,arr,text):
    w,h=p.rect.width,p.rect.height
    ink=1-np.asarray(arr,dtype=float)/255
    words=p.get_text('dict',flags=0)['blocks']
    spans=[(sp['size']/h,(sp['bbox'][0]+sp['bbox'][2])/(2*w),sp['bbox'][1]/h)
           for b in words for l in b.get('lines',[]) for sp in l['spans']
           if sp['text'].strip() and sp['bbox'][1]<.22*h]
    size,center,pos=max(spans,default=(0,.5,0))
    return text,ink,(size,abs(center-.5),pos)

def geometry(items):
    texts=[a for a,_,_ in items]
    out=[]
    for i,((a,x,_),(b,y,top)) in enumerate(zip(items,items[1:]),1):
        t,removed=heading(b,texts[:i]+texts[i+1:])
        title=t[:48]
        sign=bool(SIGN.search(a[-100:]))
        active=y[:18].mean(1)>.009
        yr=int(active.argmax()) if active.any() else 17
        layer=y[yr:yr+4]
        f=dict(blank=not b,repeat_index=removed,label=bool(LABEL.match(t)),
               form=bool(BLOCK.search(title)),extra=bool(EXTRA.search(title)),
               start=bool(FORM.search(title)),end=sign,
               section=bool(CONT.match(title)),back=bool(BACK.search(title[:25])),
               paired=bool(sign and (BLOCK.search(title) or EXTRA.search(title))))
        f.update(v_font=top[0],v_center=top[1],v_title_y=top[2],v_top=yr,
                 v_prev_bottom=x[63:76].mean(),v_prev_mass=x.mean(),v_mass=y.mean(),
                 v_title_center=layer[:,18:46].mean()-layer[:,:15].mean(),
                 v_width=(layer.max(0)>.05).mean(),v_rules=(y.mean(1)>.21).mean(),
                 v_header_delta=np.abs(x[:15]-y[:15]).mean(),v_gap=np.abs(x-y).mean())
        out.append({k:round(float(v),6) for k,v in f.items()})
    return out
