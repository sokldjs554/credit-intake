"""Freeze, then measure separate text and image paths for the submitted amount KIE."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import sys,json
from PIL import Image,ImageFont,ImageDraw,ImageFilter
from tools.amount_forms import ROOT,DIR,ocr,KOR
from tools.title_forms import render,pixels
from extract.application_amount import select_amount,field_status

OUT=DIR/'holdout'
def entries():
    for k,fam in enumerate(['J','K']):
        n=64+7*k
        label='신청 금액'
        def pair(value):
            return (label,value)
        docs=[
          ([('한도 금액','93,000,000 원'),pair(f'{n},750,000 원')],n*1000000+750000),
          ([pair(f'{n},125 천원'),('수수료','3,200 원')],n*1000000+125000),
          ([pair(f'{n} 백만원')],n*1000000),
          ([pair('0 원')],0),
          ([pair(f'{n},000 원'),pair(f'{n} 천원')],n*1000),
          ([('기존 한도','800 천원'),pair(f'{n}3100원')],n*10000+3100),
          ([pair(f'{n},800')],None),
          ([pair(f'{n},000 원'),pair(f'{n+1},000 원')],None),
          ([('입금',f'{n},000 원'),('출금','4,500 원')],None),
          ([pair(''),('기존 한도','300,000 원')],None),
          ([pair(f'{n},11 원')],None),
          ([pair(f'{n} 백만원'),pair('5,000')],None)]
        for i,(fields,target) in enumerate(docs,1):
            yield dict(key=f'{fam}{i:02}',family=fam,fields=fields,expected=target)

def draw(doc,mode):
    a=doc['family']=='J'
    color='#192756' if a else '#702917'
    img=Image.new('RGB',(720,476),'white')
    d=ImageDraw.Draw(img)
    family='Noto'+('Sans' if a else 'Serif')+'CJK-Regular.ttc'
    def put(x,y,s,size):
        face=ImageFont.truetype('/usr/share/fonts/opentype/noto/'+family,size,index=1)
        d.text((x,y),s,fill=color,font=face)
    put(33,25,'운전 자금 신청 내역' if a else '시설 자금 신청 내역',32)
    put(525,32,'서식 '+doc['key'],21)
    d.line((28,98,685,98),color,3)
    boxes=[]
    for j,(name,value) in enumerate(doc['fields']):
        y=(135 if a else 162)+(88 if a else 97)*j
        left,right=([35,y,224,y+65],[255,y,680,y+65]) if a else ([42,y,292,y+65],[310,y,670,y+65])
        d.rectangle((left[0]-4,y-3,left[2]+2,y+68),'#e5edff' if a else '#f9f2ec')
        put(left[0]+12,y+10,name,25 if a else 22)
        put(right[0]+8,y+10,value,25 if a else 21)
        d.line((32,y+70,680,y+70),color)
        boxes.append((left,right))
    put(32,393,'가상 자료   /   심사 및 증빙 효력 없음',19)
    if mode=='blur':img=img.filter(ImageFilter.GaussianBlur(1.35))
    return img,boxes

def freeze():
    docs=list(entries())
    hashes=set(json.loads((DIR/'recheck.json').read_text())['images'].values())
    for doc in docs:
        doc['hashes']={}
        for mode in ('clean','blur'):
            im,boxes=draw(doc,mode)
            key=pixels(im)
            assert key not in hashes
            hashes.add(key)
            doc['hashes'][mode]=key
        doc['boxes']=boxes
    assert len(docs)==len({d['key'] for d in docs})==24
    files=['extract/application_amount.py','tools/amount_forms.py','tools/amount_trial.py',
           'docs/amount-holdout.md','records/13/holdout/results.json','records/13/holdout/manifest.json','tools/title_forms.py']
    frozen=dict(synthetic=True,docs=docs,lock={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in files})
    dest=OUT/'manifest.json'
    text=json.dumps(frozen,ensure_ascii=False,indent=2)+'\n'
    if dest.exists() and text!=dest.read_text():raise ValueError('frozen design changed')
    dest.write_text(text)

def measure(rows,target):
    amount,ids,reason=select_amount(rows,(1,1))
    status=field_status(amount,reason)
    if target is None:flag='safe_hold' if amount is None else 'unsafe_fill'
    else:flag='correct' if target==amount else 'missed' if amount is None else 'wrong'
    return dict(amount=amount,ids=ids,reason=reason,status=status,outcome=flag,
                unsafe_ready=status=='ready' and (amount!=target or not target))

def analyze(doc,mode,folder):
    fields=doc['fields']
    if mode!='text':
        im,_=draw(doc,mode)
        assert pixels(im)==doc['hashes'][mode]
        fields=[[ocr(im,box,folder) for box in pair] for pair in doc['boxes']]
    rows=[dict(page=1,id=f'{doc["key"]}-{j}',label=x,value=y,label_box=b[0],value_box=b[1])
          for j,((x,y),b) in enumerate(zip(fields,doc['boxes']),1)]
    expected=[r['id'] for r,f in zip(rows,doc['fields']) if f[0]=='신청 금액']
    metric=measure(rows,doc['expected'])
    return dict(key=doc['key'],family=doc['family'],condition=mode,expected=doc['expected'],rows=rows,
                evidence_match=expected==metric['ids'],**metric)

def prior(folder):
    h=ROOT/'records/13/holdout'
    trial=json.loads((h/'results.json').read_text())
    docs={d['id']:d for d in json.loads((h/'manifest.json').read_text())['documents']}
    report=[]
    for r in trial['rows']:
        if r['condition'] not in ('clean','conflict') or r['joint']!=0:continue
        doc=docs[r['doc']]
        im=render(doc,1,r['condition'])
        assert pixels(im)==doc['image_hashes'][r['condition']][0]
        rows=[]
        for i in range(4):
            y=174+45*i
            a,b=[23,y+2,107,y+35],[114,y+2,311,y+35]
            rows.append(dict(page=1,id=str(i+1),label=ocr(im,a,folder),value=ocr(im,b,folder),label_box=a,value_box=b))
        target=30000000 if r['condition']=='clean' else None
        report.append(dict(doc=r['doc'],condition=r['condition'],expected=target,rows=rows,**measure(rows,target)))
    return report

def run(folder,dest):
    plan=json.loads((OUT/'manifest.json').read_text())
    for k,v in plan['lock'].items():
        assert sha256((ROOT/k).read_bytes()).hexdigest()==v,k
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    report={}
    for mode in ['text','clean','blur']:
        rows=[analyze(d,mode,folder) for d in plan['docs']]
        counts=Counter(r['outcome'] for r in rows)
        counts.update(unsafe_ready=sum(r['unsafe_ready'] for r in rows),
                      evidence_match=sum(r['evidence_match'] for r in rows))
        report[mode]=dict(counts=counts,rows=rows)
        print(mode,counts,flush=True)
    report['regression']=prior(folder)
    print([(r['doc'],r['amount'],r['reason']) for r in report['regression']])
    out=json.dumps(report,indent=2,ensure_ascii=False)+'\n'
    if dest.exists() and dest.read_text()!=out:raise ValueError('use new path')
    dest.write_text(out)

if __name__=='__main__':
    if sys.argv[1]=='freeze':freeze()
    else:run(Path(sys.argv[1]),Path(sys.argv[2]))
