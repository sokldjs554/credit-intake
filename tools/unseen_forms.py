"""Frozen synthetic intake families C/D/E. No predictions or model imports during generation."""
from pathlib import Path
import json
from hashlib import sha256
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont,ImageFilter

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'records/10'
CONDITIONS=('clean','blur','absent','moved','mixed')
NAMES='정원 이든 세림 연화 비전 두리 희망 무진 이랑 수림 오성 건우 예림 해안 솔빛 한봄 모아 창명'.split()
TITLES={'credit':'시설자금 융자 신청','tax':'납부 사실 증명','register':'사업체 등록 요약',
        'ledger':'계좌별 거래 현황','statement':'결산 보고서'}
LABELS={'credit':['신청 금액','대출 목적','희망 일자','상환 기간','담보 사항'],
        'tax':['확인 기준일','관할 지점','세목','납부액','발급 일자'],
        'register':['업태','본점 소재지','개업일','분류','자본금'],
        'statement':['당좌 자산','고정 자산','단기 부채','영업 비용','당기 순익'],
        'ledger':['전월 이월','입금 합계','출금 합계','당월 이자','잔액']}


def packet(i):
    family='CDE'[i//6]
    docs=[('tax',1),('register',1),('ledger',2+i%3),('statement',2+i%3)]
    if i%2:docs.reverse()
    r=(i*3)%4
    docs=docs[r:]+docs[:r]
    r=(i*2+1)%5
    docs[r:r]=[('credit',2),('credit',2)]
    result=[]
    ref=f'V{i+1:02}'
    for j,(kind,n) in enumerate(docs):
        for k in range(1,n+1):
            result.append(dict(packet=ref,family=family,company='가상 '+NAMES[i]+'개발',pos=len(result)+1,
                 doc=f'{ref}-{j+1}',key=f'{ref}-{j+1}-{k}',kind=kind,ordinal=k,total=n,
                 blur=[1.4,1.8,2.2][(i//6+i%2+i%3)%3]))
    return result


@lru_cache(None)
def font(style,size,bold):
    face='Serif' if style=='D' else 'Sans'
    weight='Bold' if bold else 'Regular'
    return ImageFont.truetype(f'/usr/share/fonts/opentype/noto/Noto{face}CJK-{weight}.ttc',size,index=1)


def printed(row,c):
    return c!='absent' and (c!='mixed' or int(row['doc'][-1])%2==1)


def render(row,c):
    im=Image.new('RGB',(336,470),'white')
    d=ImageDraw.Draw(im)
    f=row['family']
    ink,light={'C':('#134063','#e9f4fa'),'D':('#47241e','#faede2'),'E':('#321d69','#f2edfb')}[f]
    def put(x,y,msg,n=12,b=False,color=ink,anchor='lt'):
        d.text((x,y),str(msg),fill=color,font=font(f,n,b),anchor=anchor)
    kind=row['kind']
    title=TITLES[kind]
    index=int(row['packet'][1:])
    number=row['ordinal']
    ref=100*index+int(row['doc'][-1])
    company=row['company']
    if f=='C':
        d.rectangle((0,0,10,408),fill=ink)
        put(25,17,'법인 금융  /  서류 제출용 견본',11)
        put(25,42,title,22,True)
        put(316,78,company,14,True,anchor='rt')
        d.rectangle((24,102,318,135),fill=light)
        put(31,112,f'참조 번호   Q-{ref:04}      접수 창구   동부',12)
    elif f=='D':
        d.line((18,26,318,26),fill=ink,width=1)
        put(168,44,title,21,True,anchor='mt')
        d.line((18,81,318,81),fill=ink,width=3)
        put(18,99,company,14,True)
        put(318,99,f'문서  Q-{ref:04}',12,anchor='rt')
        put(18,128,'아래와 같이 기초 자료를 제출합니다.',12)
    else:
        d.rectangle((0,0,335,95),fill=light)
        d.rounded_rectangle((18,17,55,54),radius=9,fill=ink)
        put(28,27,'예',16,True,'white')
        put(68,24,title,19,True)
        put(18,67,company,13)
        put(316,67,f'Q-{ref:04}',12,anchor='rt')
        put(18,116,'기업심사팀   /   제출 항목별 확인 내역',14,True)
    amount=(ref+number*17)*110
    vals=[f'{2026}-{index%9+1:02}-12','서부 지원실','일반','12개월','해당 없음']
    if kind=='credit':vals=[f'{amount:,} 천 원','시설 확충','2026년 12월','36개월','보증서']
    if kind=='register':vals=['서비스','모의시 한빛로','2020년 3월','법인',f'{amount:,} 원']
    if kind=='tax':vals[3]=f'{amount:,} 원'
    for j,name in enumerate(LABELS[kind]):
        val=f'{amount+j*881:,} 원' if kind in ('ledger','statement') else vals[j]
        y=159+39*j
        if f=='C':
            d.rectangle((25,y,318,y+32),outline=ink)
            d.line((139,y,139,y+32),fill=ink)
        elif f=='D':
            d.line((20,y+28,317,y+28),fill=ink)
        elif j%2==0:d.rectangle((18,y,317,y+31),fill=light)
        put(33,y+8,name,12,True)
        put(303,y+8,val,12,anchor='rt')
    put(23,365,f'제출 항목   확인 내역      관리 코드  {amount+number:06}',11)
    put(23,391,'가상 예시  ·  증빙 효력 없음',11)
    if printed(row,c):
        x={'C':40,'D':156,'E':208}[f] if c=='moved' else {'C':266,'D':270,'E':277}[f]
        y={'C':429,'D':437,'E':431}[f]
        text=f"{number} / {row['total']}" if f!='E' else f"{number}/{row['total']}"
        put(x,y,text,{'C':15,'D':13,'E':16}[f],f!='C')
    if c=='blur':im=im.filter(ImageFilter.GaussianBlur(row['blur']))
    return im


def freeze():
    import base64,lzma
    from tools.recheck_dataset import image_payload
    packets=[packet(i) for i in range(18)]
    old=json.loads((ROOT/'records/08/manifest.json').read_text())
    assert not {p[0]['company'] for p in old['packets']} & {p[0]['company'] for p in packets}
    seen={h for row in old['hashes'].values() for h in row.values()}
    keys,b=image_payload()
    raw=lzma.decompress(base64.b64decode(b))
    size=336*470*3
    seen.update(sha256(raw[i:i+size]).hexdigest() for i in range(0,len(raw),size))
    by_hash={}
    hashes={}
    for pages in packets:
        assert len(pages) in (10,12,14) and len({p['doc'] for p in pages})==6
        for p in pages:
            hashes[p['key']]={}
            for c in CONDITIONS:
                h=sha256(render(p,c).tobytes()).hexdigest()
                assert h not in seen and by_hash.setdefault(h,p['key'])==p['key']
                hashes[p['key']][c]=h
    assert len(hashes)==216
    file=OUT/'manifest.json'
    data=json.dumps(dict(packets=packets,hashes=hashes,conditions=CONDITIONS),ensure_ascii=False,indent=2)+'\n'
    if file.exists() and file.read_text()!=data:raise ValueError('Locked manifest mismatch')
    file.write_text(data)
    print('locked',len(hashes),len(by_hash),sha256(data.encode()).hexdigest())


if __name__=='__main__':
    freeze()
