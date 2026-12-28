"""Rebuild evaluation PDFs locally from official downloads. Page numbers are 1-based."""
import hashlib,json,sys
from pathlib import Path
import fitz
from urllib.request import urlopen

SOURCES={
  "1_9": "http://moorimcapital.co.kr/bbs/download.php?tbl=notice&no=24",
  "4_7": "https://www.goryosb.co.kr/common/download/bNEPAChhT36Z%252Fa4OGXKBig%3D%3D",
  "14_7": "https://ajuib.co.kr/upload/manage/officialnotice/e8ae009e-3c62-4102-a648-6fdb93666f22_%EA%B2%B0%EC%82%B0%EA%B3%B5%EA%B3%A0_51%EA%B8%B0%20%EB%8C%80%EC%B0%A8%EB%8C%80%EC%A1%B0%ED%91%9C(%EC%9E%AC%EB%AC%B4%EC%83%81%ED%83%9C%ED%91%9C)_%EC%97%B0%EA%B2%B0.pdf",
  "11_5": "https://mercedes-benz-financial.co.kr/wp-content/uploads/2019/08/190809-%ED%95%A0%EB%B6%80%EA%B8%88%EC%9C%B5%EC%95%BD%EC%A0%95%EC%84%9C.pdf"
}
ROOT=Path(__file__).resolve().parents[1]
LOCK=ROOT/'records/130/frozen.json'
# Each segment represents exactly one reference unit.
PACKETS={
 'fresh':[('1_9',1,2,5),('1_9',3,3,5),('4_7',6,12,2),('14_7',1,1,2)],
 'related':[('11_5',2,2,5),('11_5',3,4,5),('11_5',5,5,5),('11_5',6,6,5),('11_5',7,7,5)]
}
def digest(raw):return hashlib.sha256(raw).hexdigest()

def rebuild(work):
    src={}
    for key,url in SOURCES.items():
        p=work/(key+'.pdf')
        if not p.exists(): p.write_bytes(urlopen(url,timeout=40).read())
        src[key]=digest(p.read_bytes())
    out={'sources':src,'urls':SOURCES,'pymupdf':fitz.VersionBind,'assetsKRW':{'4_7':1787103633750,'14_7':341713923239}}
    for key,parts in PACKETS.items():
        pdf=fitz.open()
        spans=[]
        for name,start,end,kind in parts:
            first=len(pdf)+1
            with fitz.open(work/(name+'.pdf')) as d:
                pdf.insert_pdf(d,from_page=start-1,to_page=end-1,links=False,annots=False,widgets=False)
            spans.append([first,len(pdf),kind])
        data=pdf.tobytes(no_new_id=True,garbage=3)
        out[key]=dict(sha256=digest(data),parts=parts,spans=spans)
        (work/(key+'.pdf')).write_bytes(data)
    return json.loads(json.dumps(out))

if __name__=='__main__':
    if rebuild(Path(sys.argv[1]))!=json.loads(LOCK.read_bytes()):
        sys.exit('source or packet mismatch')
