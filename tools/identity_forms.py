"""Synthetic applicant/registration pairs for development. No real identifiers."""
from hashlib import sha256
import json,sys
from pathlib import Path
from PIL import Image,ImageDraw
from tools.amount_forms import ROOT,ocr,KOR
from tools.sample_forms import font

NAMES=['가상 나무','가상 하늘','가상 별빛','가상 바다','가상 구름','가상 다온',
       '가상 소리','가상 초록','가상 연못','가상 파도','가상 산들','가상 새벽']
FIELDS=('기업번호','상호','대표자')
def pair(i):
    code=str(120300+i)
    who='가상 대표'
    base=[code,NAMES[i],who]
    app=list(zip(FIELDS,base))
    reg=app.copy()
    if i==1: reg[1]=(FIELDS[1],NAMES[i].replace(' ',''))
    if i==2: reg[0]=(FIELDS[0],code[:3]+'-'+code[3:])
    if i==3: reg[0]=(FIELDS[0],'720303')
    if i==4: reg[1]=(FIELDS[1],'가상 은하')
    if i==5: reg[2]=(FIELDS[2],'가상 대리')
    if i==6: reg=[('기업번호','720306'),('상호','가상 연필'),('대표자','가상 대리')]
    if i==7: reg=reg[:2]
    if i==8: app[0]=('기업번호','12030')
    if i==9: app.append(('상호','가상 폭포'))
    if i==10: reg.append(reg[0])
    if i==11: reg[2]=('대표자','')
    return [app,reg]

def render(key,page,fields):
    im=Image.new('RGB',(692,500),'white')
    d=ImageDraw.Draw(im)
    d.text((30,16),'가상 접수  /  '+key+'  ·  검증용',font=font(17),fill='#714333')
    d.text((30,56),'기업 여신 신청서' if page==1 else '사업자등록증',font=font(32,True),fill='#1b205a')
    d.line((30,115,660,115),'#241f70',3)
    boxes=[]
    for i,(label,v) in enumerate(fields):
        y=144+71*i
        d.text((40,y),label,font=font(25,True),fill='black')
        d.text((245,y),v,font=font(27),fill='black')
        boxes.append(([30,y-5,216,y+49],[230,y-5,635,y+49]))
        d.line((30,y+54,660,y+54),'#d4d2ee')
    d.text((30,453),'모의 기업번호 6자리    /    공식 증빙으로 사용할 수 없습니다.',font=font(16),fill='#373054')
    return im,boxes

def generate(folder):
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    data=[]
    for i in range(len(NAMES)):
        key=f'P{i+1:02}'
        rows=[]
        for pg,fields in enumerate(pair(i),1):
            im,boxes=render(key,pg,fields)
            for j,(a,b) in enumerate(boxes,1):
                rows.append(dict(id=f'{key}-{pg}-{j}',page=pg,revision=2,
                       label=ocr(im,a,folder),value=ocr(im,b,folder),label_box=a,value_box=b))
        # Superseded OCR can be present in a local cache. Never use it for a current decision.
        rows.append(dict(rows[0],id=key+'-previous',revision=1,value='999999'))
        data.append(dict(key=key,revision=2,application=[1,1],registration=[2,2],rows=rows,
                         expected_match=i in (0,1,2,10)))
        print(key,[(r['label'],r['value']) for r in rows[:-1]],flush=True)
    return dict(synthetic=True,kor_sha256=KOR,cases=data)

if __name__=='__main__':
    out=generate(Path(sys.argv[1]))
    (ROOT/'records/16/pairs.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
