"""Run Korean OCR on both title crops, retaining words in original page coordinates."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import groupby
import json, os, subprocess, sys, csv
from PIL import Image
from tools.prepare_document import unsupported_pages
from tools.check_dataset import unpack
from tools.recheck_packet import frozen,ROOT
from tools.checks import fixtures

KOR='6b85e11d9bbf07863b97b3523b1b112844c43e713df8b66418a081fd1060b3b2'
BOX=(10,51,327,101)
R=ROOT/'records'

def pages():
    sample,_,_=frozen()
    images=unpack(sample['keys'],sample['payload'])
    titles,extra=unsupported_pages()
    meta=json.loads((R/'12/unknown.json').read_text())
    assert meta['titles']==titles and meta['pixels']==[sha256(im.tobytes()).hexdigest() for im in extra]
    known={}
    for g in fixtures()[6:]:
        for doc,rows in groupby(g,lambda p:p['doc']):
            known[doc]=images[next(rows)['key']]
    return {**known,**{f'U{i}':im for i,im in enumerate(extra,1)}}

def read(im,scale,folder):
    a,b,x,y=BOX
    crop=im.crop(BOX).convert('L').resize(((x-a)*scale,(y-b)*scale),Image.Resampling.LANCZOS)
    stream=BytesIO()
    crop.save(stream,'PNG')
    cmd=['tesseract','stdin','stdout','--tessdata-dir',str(folder),'-l','kor','--psm','7','-c','tessedit_create_tsv=1']
    proc=subprocess.run(cmd,input=stream.getvalue(),capture_output=True,timeout=20,check=True,
                        env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    words=[]
    for row in csv.DictReader(StringIO(proc.stdout.decode()),delimiter='\t',quoting=csv.QUOTE_NONE):
        if row['level']!='5' or not row['text'].strip():
            continue
        l,t,w,h=(int(row[k]) for k in ['left','top','width','height'])
        words.append(dict(text=row['text'],confidence=float(row['conf']),
             box=[a+l//scale,b+t//scale,a+(l+w+scale-1)//scale,b+(t+h+scale-1)//scale]))
    return dict(scale=scale,text=' '.join(w['text'] for w in words),words=words)

def main(folder):
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    evidence={}
    for key,im in pages().items():
        evidence[key]=dict(pixels=sha256(im.tobytes()).hexdigest(),views=[read(im,s,folder) for s in (2,3)])
        print(key,[v['text'] for v in evidence[key]['views']])
    out=dict(engine=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0],
             kor_sha256=KOR,box=BOX,synthetic=True,evidence=evidence)
    (R/'13/titles.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    main(Path(sys.argv[1]))
