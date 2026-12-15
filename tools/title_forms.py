"""Fresh, non-personal synthetic forms. This module never runs inference."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
import json
from PIL import Image,ImageFont,ImageDraw,ImageFilter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'records/13/holdout'
COMPANIES=['가상 비단금속','가상 산호정밀','가상 여울인쇄','가상 미르전자','가상 별빛환경','가상 연두화학']
TITLES=['기업 여신 신청서','사업자등록증','재무제표','납세증명서','거래내역서','재직증명서','사업자등록 신청서','거래명세표']
LENGTHS=[2,1,3,1,2,1,1,1]
CONDITIONS=['clean','blur','moved','conflict']
FIELDS=[('신청 금액','운전 자금','상환 기간'),('사업장','등록일','사업 종류'),
        ('자산 총계','부채 총계','자본 총계'),('세목','발급 목적','유효 기한'),
        ('거래일','입금','출금'),('소속','직책','재직 기간'),('희망 개업일','신청 구분','영업장'),
        ('품목','수량','공급가액')]

@lru_cache(None)
def font(fam,size,bold=False):
    name='Noto'+('Serif' if fam=='F' else 'Sans')+'CJK-'+('Bold' if bold else 'Regular')+'.ttc'
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/'+name,size,index=1)

def records():
    return [dict(id=f'H{j+1:02}-{k+1:02}',group=f'H{j+1:02}',company=c,family='EFG'[j//2],
                 kind=k,expected=k if k<5 else -1,pages=LENGTHS[k],serial=300+j*13+k)
            for j,c in enumerate(COMPANIES) for k in range(len(TITLES))]

def render(doc,number,condition):
    f,k=doc['family'],doc['kind']
    if number!=1:condition='clean'
    ink,accent,soft={'E':('#112842','#19488b','#eaf2ff'),'F':('#382535','#874231','#fff1e7'),
                     'G':('#261f50','#6137a4','#f2edff')}[f]
    im=Image.new('RGB',(336,470),'white')
    d=ImageDraw.Draw(im)
    def put(x,y,text,size=12,bold=False,color=ink):
        d.text((x,y),text,font=font(f,size,bold),fill=color)
    if f=='E':
        d.rectangle((16,12,20,46),accent)
        put(26,18,'기업 서식    /    가상 자료',12,True,accent)
        d.line((16,104,320,104),ink,2)
    elif f=='F':
        d.rectangle((7,6,328,463),outline=accent,width=2)
        put(93,15,'증빙 서류   ·   연습용',13,True,accent)
        d.line((22,107,312,107),accent)
    else:
        d.rectangle((0,0,335,39),accent)
        put(19,7,'접수 지원실    |    합성 예시',13,True,'white')
        d.rectangle((14,104,321,134),soft)
    heading=TITLES[(k+1)%5] if condition=='conflict' else TITLES[k]
    fs={'E':22,'F':20,'G':18}[f]
    x={'E':18,'F':int((336-d.textlength(heading,font=font(f,fs,True)))/2),'G':36}[f]
    if condition=='moved':
        d.rectangle((10,9,326,47),'white')
        put(x,10,heading,fs,True)
    else:
        put(x,58 if f!='G' else 65,heading,fs,True)
    if condition=='blur':
        box=(10,51,327,101)
        im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(1.8)),box)
    put(21,109,doc['company'],14,True,accent)
    put(217,112,f"관리 {doc['serial']} / {number}",11)
    put(22,143,('신청 사항','등록 정보','회계 기준일','세금 납부 내역','예금 거래 기록','근무 확인','신규 사업 신청','납품 내역')[k],14,True)
    if k in (2,4,7):
        for i in range(8):
            y=172+i*27
            if not i or i%2==0:d.rectangle((20,y,315,y+26),accent if not i else soft)
            vals=FIELDS[k] if i==0 else (f'{number}월 {i:02}일' if k==4 else f'항목 {i:02}',f'{(doc["serial"]+i)*300:,}',f'{(number+i)*500:,}')
            for j,value in enumerate(vals):put(26+j*98,y+4,value,11,False,ink if i else 'white')
            d.line((20,y+26,315,y+26),accent)
    else:
        values={0:['30,000,000 원','설비 보수','24개월'],1:['가상구 서식로','2025.03.12','제조업'],
                3:['법인세','금융기관 제출','2027.01.31'],5:['생산팀','담당','2년'],
                6:['2027.02.02','신규','가상구 예시길']}[k]
        for j,(a,b) in enumerate(zip(FIELDS[k]+('발급 기준',),values+['2026.12.01'])):
            y=174+j*45
            if f=='F':d.rectangle((21,y,313,y+37),outline=accent)
            else:d.rectangle((22,y,111,y+36),soft)
            put(26,y+7,a,12,True)
            put(123,y+7,b,12)
            if f=='E':d.line((21,y+37,313,y+37),accent)
        put(22,375,'이 서식은 접수 흐름 검증용입니다.',11)
    d.line((20,413,315,413),ink)
    put(21,425,'가상 발급처  ·  증빙 효력 없음',11,False,accent)
    put(269,425,f"{number} / {doc['pages']}",12)
    return im

def pixels(im):
    return sha256(im.tobytes()).hexdigest()

def manifest():
    from tools.check_dataset import unpack
    from tools.recheck_dataset import image_payload
    r=ROOT/'records'
    prior={pixels(im) for im in unpack(*image_payload()).values()}
    prior.update(json.loads((r/'12/unknown.json').read_text())['pixels'])
    old_names=set()
    for old in ['08','10']:
        m=json.loads((r/old/'manifest.json').read_text())
        prior.update(x for hashes in m['hashes'].values() for x in hashes.values())
        old_names.update(p['company'] for g in m['packets'] for p in g)
    assert old_names.isdisjoint(COMPANIES)
    docs=records()
    seen=set()
    for doc in docs:
        doc['image_hashes']={}
        for c in CONDITIONS:
            hashes=[pixels(render(doc,i,c)) for i in range(1,doc['pages']+1)]
            doc['image_hashes'][c]=hashes
            for key in (hashes if c=='clean' else hashes[:1]):
                assert key not in prior and key not in seen
                seen.add(key)
            assert hashes[1:]==doc['image_hashes']['clean'][1:]
    return dict(synthetic=True,documents=docs,conditions=CONDITIONS,distinct_images=len(seen))

if __name__=='__main__':
    data=json.dumps(manifest(),ensure_ascii=False,indent=2)+'\n'
    dest=OUT/'manifest.json'
    if dest.exists() and dest.read_text()!=data:raise ValueError('Frozen inputs changed')
    dest.write_text(data)
    print(sha256(data.encode()).hexdigest())
