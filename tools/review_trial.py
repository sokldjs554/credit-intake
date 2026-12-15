"""Pre-register paired printed amount cells. Run actual OCR on the locked inputs."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import base64,sys,json,subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from tools.prepare_amount_review import prepare_cell
from tools.amount_forms import ocr,ROOT,KOR
from tools.check_amount_review import evaluate
from extract.application_amount import parse_won
from extract import amount_review

OUT=ROOT/'records/15/holdout'

def examples():
    for group,n in [('L',43),('M',86)]:
        for i in range(12):
            value=(n*1000+113*i+9)*(1 if i%3 else 100)
            unit,scale=[('원',1),('천원',1000),('백만원',1000000)][i%3]
            if unit=='백만원':value=n+i
            written=f'{value:,}' if i<8 else str(value)
            yield dict(key=f'{group}{i+1:02}',family=group,text=written+' '+unit,expected=value*scale)
        for j,s in enumerate([f'{n},73 원',f'1,{n},752 원',f'{n}.13 원',f'{n},8 원',f'{n},810',
                              f'{n} 962 원',f'-{n} 천원','0 원'],13):
            yield dict(key=f'{group}{j:02}',family=group,text=s,expected=0 if j==20 else None)

def draw(d,mode):
    is_l=d['family']=='L'
    face='NotoSansCJK-Regular.ttc' if is_l else 'NotoSerifCJK-Regular.ttc'
    font=ImageFont.truetype('/usr/share/fonts/opentype/noto/'+face,23 if is_l else 20,index=1)
    im=Image.new('RGB',(368,62),'white')
    ImageDraw.Draw(im).text((16 if is_l else 30,11),d['text'],fill='#1d2436',font=font)
    if mode=='blur':im=im.filter(ImageFilter.GaussianBlur(1.45))
    return im

def digest(im):
    return sha256(im.convert('L').tobytes()).hexdigest()

def freeze():
    data=json.loads((ROOT/'records/15/cells.json').read_text())
    old={digest(Image.open(BytesIO(base64.b64decode(c['png'])))) for name in ('development','regression')
         for item in data[name] for c in item['cells']}
    docs=list(examples())
    assert len(docs)==40 and sum((d['expected'] or 0)>0 for d in docs)==24
    for d in docs:
        d['hashes']={mode:digest(draw(d,mode)) for mode in ('clean','blur')}
    hashes={h for d in docs for h in d['hashes'].values()}
    assert not hashes.intersection(old) and len(hashes)==80
    paths=['docs/amount-review-holdout.md','tools/review_trial.py','tools/amount_forms.py',
           'tools/prepare_amount_review.py','tools/check_amount_review.py','extract/application_amount.py',
           'extract/amount_review.py','records/15/submission.json']
    text=json.dumps(dict(synthetic=True,items=docs,lock={p:sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}),
                    ensure_ascii=False,indent=2)+'\n'
    dest=OUT/'manifest.json'
    if dest.exists() and dest.read_text()!=text:raise ValueError('unexpected input change')
    dest.write_text(text)

def run(folder,dest):
    plan=json.loads((OUT/'manifest.json').read_text())
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    for path,h in plan['lock'].items():
        assert sha256((ROOT/path).read_bytes()).hexdigest()==h,path
    samples=[]
    for d in plan['items']:
        for mode in ('clean','blur'):
            im=draw(d,mode)
            assert digest(im)==d['hashes'][mode]
            box=[0,0,*im.size]
            first=ocr(im,box,folder)
            cell=prepare_cell(im,box,folder)
            samples.append(dict(key=d['key'],condition=mode,expected=d['expected'],initial=parse_won(first),
                                cells=[dict(id=d['key'],value=first,**cell)]))
    result=evaluate(vars(amount_review),parse_won,samples)
    result['synthetic']=True
    result['engine']=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0]
    result['manifest']=sha256((OUT/'manifest.json').read_bytes()).hexdigest()
    a,b=(result['summary']['blur'][k] for k in ('ink','ocr'))
    result['ink_dominates']=a['unsafe']<b['unsafe'] and a['correct']>=b['correct']
    text=json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    if dest.exists() and dest.read_text()!=text:raise ValueError('use a fresh destination')
    dest.write_text(text)

if __name__=='__main__':
    if sys.argv[1]=='freeze':freeze()
    else:run(Path(sys.argv[1]),Path(sys.argv[2]))
