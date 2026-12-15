"""Diagnostic data, separate from the locked step 14 scores. No label enters the recognizer."""
from hashlib import sha256
from io import BytesIO
import base64,json,os,subprocess,sys
from pathlib import Path
from PIL import Image,ImageFilter,ImageOps
from tools.amount_trial import OUT,draw
from tools.amount_forms import ROOT,draw_case,ocr,KOR
from extract.application_amount import parse_won

DEV=[('12,380,900 원',12380900),('6,000 천원',6000000),('37 백만원',37000000),
     ('362800 원',362800),('49,28 원',None),('81,000',None),('0 원',0),('25,6,000 원',None),
     ('1,900 원',1900),('97,623,000 원',97623000),('123,457 천원',123457000),('',None)]

def prepare_cell(image,box,folder):
    crop=image.crop(tuple(box)).convert('L')
    buf=BytesIO()
    crop.save(buf,'PNG')
    view=ImageOps.autocontrast(crop.filter(ImageFilter.UnsharpMask(radius=2,percent=170,threshold=3)))
    extra=BytesIO()
    view.save(extra,'PNG')
    cmd=['tesseract','stdin','stdout','--tessdata-dir',str(folder),'-l','kor','--psm','7']
    raw=subprocess.run(cmd,input=extra.getvalue(),capture_output=True,timeout=20,check=True,
                       env={**os.environ,'OMP_THREAD_LIMIT':'1'}).stdout.decode().strip()
    return dict(png=base64.b64encode(buf.getvalue()).decode(),second=raw)

def main(folder):
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    items=[]
    for i,(text,target) in enumerate(DEV,1):
        for mode in ['clean','blur']:
            key=f'Q{i:02}'
            image,boxes=draw_case(key,[('신청금액',text)],1)
            if mode=='blur':image=image.filter(ImageFilter.GaussianBlur(1.5))
            box=boxes[0][1]
            raw=ocr(image,box,folder)
            items.append(dict(key=key,condition=mode,expected=target,initial=parse_won(raw),
                              cells=[dict(id=key,value=raw,**prepare_cell(image,box,folder))]))
    scores=json.loads((OUT/'results.json').read_text())
    docs=json.loads((OUT/'manifest.json').read_text())['docs']
    replay=[]
    for mode in ['clean','blur']:
        for d,row in zip(docs,scores[mode]['rows']):
            assert d['key']==row['key']
            image,_=draw(d,mode)
            assert sha256(image.tobytes()).hexdigest()==d['hashes'][mode]
            cells=[dict(id=r['id'],value=r['value'],**prepare_cell(image,r['value_box'],folder))
                   for r in row['rows'] if r['id'] in row['ids']]
            replay.append(dict(key=row['key'],condition=mode,expected=d['expected'],initial=row['amount'],cells=cells))
    data=dict(synthetic=True,kor_sha256=KOR,development=items,regression=replay)
    (ROOT/'records/15/cells.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('prepared',len(items),len(replay))
if __name__=='__main__':
    main(Path(sys.argv[1]))
