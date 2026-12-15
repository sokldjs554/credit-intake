"""Freeze company pair holdout before running OCR. The evaluator never passes truth to compare."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
import sys, json, subprocess
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from tools.amount_forms import ROOT,ocr,KOR
from tools.identity_forms import FIELDS
from extract import company_pair as user

OUT=ROOT/'records/16/holdout'
NAMES='솔빛 바람 물결 산호 한길 이음 마루 겨울 여름 도담 강물 길목 온빛 벼리 해솔 아침 햇빛 다리 샛별 언덕 나래 들꽃 노을 우림'.split()
CASES=['same','spacing','hyphen','repeat','reverse','other_order',
       'number_change','name_change','person_change','missing','conflict','invalid']

def example(i):
    j=i%12
    number=f'{42001+i:06}'
    name='모의 '+NAMES[i]+'상사'
    who='가상 '+['가람','다솔','보람','하람'][i%4]
    fields=list(zip(FIELDS,[number,name,who]))
    registration=fields.copy()
    if j==1:registration[1]=('상호',name.replace(' ',''))
    if j==2:registration[0]=('기업번호',number[:3]+'-'+number[3:])
    if j==3:registration.append(fields[0])
    if j==5:registration.reverse()
    if j==6:registration[0]=('기업번호','8'+number[1:])
    if j==7:registration[1]=('상호',name[:-2]+'산업')
    if j==8:registration[2]=('대표자','가상 나라')
    if j==9:registration.pop()
    if j==10:registration.append(('상호','모의 세움상사'))
    if j==11:registration[0]=('기업번호',number[1:])
    return dict(key=f'Z{i+1:02}',family='N' if i<12 else 'O',case=CASES[j],revision=3+i%3,
                app_page=2 if j in (4,7,10) else 1,expected=j<6,truth=[number,name.replace(' ',''),who.replace(' ','')],
                application=fields,registration=registration)

@lru_cache(None)
def font(name,size):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/Noto'+name+'CJK-Regular.ttc',size,index=1)

def render(d,side,mode):
    n=d['family']=='N'
    app=side=='application'
    face='Sans' if n else 'Serif'
    size=(24 if n else 21) if app else (21 if n else 18)
    ink='#112646' if n else '#391942'
    im=Image.new('RGB',(630,442),'white')
    pen=ImageDraw.Draw(im)
    pen.text((23,14),'합성 기업 접수   /   '+d['key'],font=font(face,16),fill=ink)
    pen.text((23,48),'기업 여신 신청서' if app else '사업자등록증',font=font(face,28),fill=ink)
    pen.line((22,103,605,103),ink,2)
    boxes=[]
    for k,(label,v) in enumerate(d[side]):
        y=119+k*60 if n else 129+k*59
        split=186 if n else 216
        a,b=[27,y,split-5,y+49],[split+5,y,596,y+49]
        pen.rectangle((25,y-1,split,y+50),fill='#edeaf9')
        pen.text((37,y+6),label,font=font(face,size),fill=ink)
        pen.text((split+15,y+6),v,font=font(face,size),fill=ink)
        pen.line((25,y+51,602,y+51),'#c5c1dd')
        boxes.append([a,b])
    pen.text((26,380),'가상 서류    /    실제 증빙 효력 없음',font=font(face,15),fill=ink)
    if not app and mode=='blur':im=im.filter(ImageFilter.GaussianBlur(1.65))
    return im,boxes

def freeze():
    docs=[example(i) for i in range(24)]
    old=json.loads((OUT.parent/'recheck.json').read_text())
    old_numbers={x['evidence']['application']['기업번호']['value'] for x in old['rows']}
    assert not old_numbers.intersection(d['truth'][0] for d in docs)
    seen=set(old['images'].values())
    for d in docs:
        d['images']={}
        for side,mode in [('application','clean'),('registration','clean'),('registration','blur')]:
            h=sha256(render(d,side,mode)[0].tobytes()).hexdigest()
            assert h not in seen
            seen.add(h)
            d['images'][side+'_'+mode]=h
    files=['docs/company-holdout.md','tools/company_trial.py','tools/identity_forms.py','tools/amount_forms.py',
           'extract/company_pair.py','records/16/submission.json']
    data=dict(synthetic=True,lock={p:sha256((ROOT/p).read_bytes()).hexdigest() for p in files},docs=docs)
    dest=OUT/'manifest.json'
    raw=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    if dest.exists() and dest.read_text()!=raw:raise ValueError('holdout changed')
    dest.write_text(raw)

def inspect_case(d,mode,read):
    rows=[]
    rev=d['revision']
    app=d['app_page']
    for side,pg in [('application',app),('registration',3-app)]:
        variant='blur' if mode=='blur' and side=='registration' else 'clean'
        im,boxes=render(d,side,variant)
        assert sha256(im.tobytes()).hexdigest()==d['images'][side+'_'+variant]
        for i,((a,b),(label,v)) in enumerate(zip(boxes,d[side])):
            if mode!='text':label,v=read(im,a),read(im,b)
            rows.append(dict(id=f'{pg}-{i+1}',page=pg,revision=rev,label=label,value=v,label_box=a,value_box=b))
    rows.insert(0,dict(id='old',page=app,revision=rev-1,label='상호',value='이전 자료'))
    spans=([app,app],[3-app,3-app])
    passed,checks=user.compare(rows,*spans,rev)
    evidence=[[user.extract_field(rows,span,rev,f) for f in FIELDS] for span in spans]
    assert all('old' not in ids for doc in evidence for _,ids,_ in doc)
    a,b=[doc[0][0] for doc in evidence]
    only_id=a is not None and a==b
    correct_values=all(v==exp for doc in evidence for (v,_,_),exp in zip(doc,d['truth']))
    return dict(key=d['key'],family=d['family'],case=d['case'],expected=d['expected'],number=only_id,
                three=passed,checks=checks,rows=rows,evidence=evidence,
                wrong_values_in_valid_match=bool(passed and d['expected'] and not correct_values))

def counts(rows,method):
    return dict(valid_match=sum(r[method] and r['expected'] for r in rows),
                unsafe_match=sum(r[method] and not r['expected'] for r in rows),
                unnecessary_hold=sum(not r[method] and r['expected'] for r in rows),
                correct_hold=sum(not r[method] and not r['expected'] for r in rows))

def run(folder,dest):
    manifest=OUT/'manifest.json'
    m=json.loads(manifest.read_text())
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    for k,h in m['lock'].items():assert sha256((ROOT/k).read_bytes()).hexdigest()==h
    cache={}
    def read(image,box):
        patch=image.crop(tuple(box))
        key=(patch.size,sha256(patch.tobytes()).hexdigest())
        if key not in cache:cache[key]=ocr(image,box,folder)
        return cache[key]
    result=dict(synthetic=True,manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),
                engine=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0],modes={})
    for mode in ['text','clean','blur']:
        rows=[inspect_case(d,mode,read) for d in m['docs']]
        report=dict(number=counts(rows,'number'),three=counts(rows,'three'),
                    wrong_values_in_valid_match=sum(r['wrong_values_in_valid_match'] for r in rows))
        print(mode,report,flush=True)
        result['modes'][mode]=dict(summary=report,rows=rows)
    result['distinct_ocr_crops']=len(cache)
    main=result['modes']['clean']['summary']
    x,y=main['three'],main['number']
    result['improved']=x['valid_match']>=y['valid_match'] and x['unsafe_match']<y['unsafe_match']
    content=json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if dest.exists() and dest.read_text()!=content:raise ValueError('use a fresh path')
    dest.write_text(content)
if __name__=='__main__':
    if sys.argv[1]=='freeze':freeze()
    else:run(Path(sys.argv[1]),Path(sys.argv[2]))
