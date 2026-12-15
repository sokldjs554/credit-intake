"""Stage 14 development fixtures only. Fixed row/column crops, actual Tesseract OCR."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import json,os,subprocess,sys
from PIL import Image, ImageDraw
from tools.sample_forms import font
from tools.prepare_titles import KOR

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'records/14'
# Each case is a separate synthetic submission. A neighboring application is out of scope.
CASES=[
    ('W01',[('기존 한도','50,000,000 원'),('신청 금액','32,000,000 원')],32000000),
    ('W02',[('신청금액','48,000 천원'),('이자 금액','5,000 원')],48000000),
    ('W03',[('신청금액','75 백만원')],75000000),
    ('W04',[('신청금액','2,300')],None),
    ('W05',[('신청금액','15,000 원'),('신청 금액','16,000 원')],None),
    ('W06',[('입금','22,000 원'),('출금','35,000 원')],None),
    ('W07',[('신청금액','0 원')],0),
    ('W08',[('신청금액',''),('기존 한도','95,000 원')],None),
    ('W09',[('신청금액','20,000 원'),('신청 금액','20 천원')],20000),
    ('W10',[('신청금액','3,00 원')],None),
    ('W11',[('신청금액','12,000 원'),('신청금액','12')],None),
    ('W12',[('상환 금액','83,000 원'),('신청 금액','3,450 천원')],3450000)
]
def draw_case(key,fields,page):
    im=Image.new('RGB',(680,450),'white')
    d=ImageDraw.Draw(im)
    d.text((27,15),'가상 기업 접수   /   '+key+'   ·   '+str(page)+'쪽',font=font(19),fill='#25488a')
    d.text((25,55),'기업 여신 신청서',font=font(34,True),fill='#0f1842')
    d.line((25,121,655,121),'#13265a',width=3)
    boxes=[]
    for i,(label,text) in enumerate(fields):
        top=155+92*i
        d.text((40,top),label,font=font(28,True),fill='black')
        d.text((266,top),text,font=font(28),fill='black')
        d.line((27,top+64,651,top+64),'#adb5c8',2)
        boxes.append(([28,top-6,240,top+58],[249,top-6,652,top+58]))
    d.text((27,383),'교육용 가상 자료   ·   증빙 효력 없음',font=font(18),fill='#13345d')
    return im,boxes

def ocr(im,box,folder):
    crop=im.crop(tuple(box)).convert('L')
    if crop.getextrema()==(255,255):
        return ''
    buf=BytesIO()
    crop.resize((crop.width*2,crop.height*2),Image.Resampling.LANCZOS).save(buf,'PNG')
    cmd=['tesseract','stdin','stdout','--tessdata-dir',str(folder),'-l','kor','--psm','7']
    p=subprocess.run(cmd,input=buf.getvalue(),capture_output=True,timeout=20,check=True,
                     env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    return p.stdout.decode().strip()

def make(folder):
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    cases=[]
    for key,fields,expected in CASES:
        rows=[]
        for pg,lines in [(1,fields),(2,[('신청금액','91,000,000 원')])]:
            im,boxes=draw_case(key,lines,pg)
            for j,(label,value) in enumerate(boxes,1):
                rows.append(dict(id=f'{key}-{pg}-{j}',page=pg,label=ocr(im,label,folder),value=ocr(im,value,folder),
                                 label_box=label,value_box=value))
        cases.append(dict(key=key,span=[1,1],rows=rows,expected=expected))
        print(key,[(r['label'],r['value']) for r in rows],flush=True)
    record=dict(synthetic=True,engine=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0],
                weights=KOR,cases=cases)
    (DIR/'ocr.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    make(Path(sys.argv[1]))
