"""New fictional page layouts for a frozen, paired stress test. No model calls."""
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import json
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'records/08'
CONDITIONS=['clean','blur','absent','moved']
COMPANIES='은하 창호 소담 아라 지평 온유 한결 새벽 하늘 금솔 마루 별솔'.split()
TITLES={'application':'운전자금 신청 내역','business':'사업자 등록 사항','financial':'재무 현황표',
        'tax':'세금 납부 확인서','account':'예금 거래 명세'}
SECTIONS={'application':['신청인 기본 사항','자금 사용 내역','상환계획 및 서명'],
          'business':['사업장 정보'],'financial':['재무 상태','손익 요약','자본 변동'],
          'tax':['납부 내역'],'account':['입출금 내역','기간별 잔액']}


@lru_cache(None)
def font(family,n,bold=False):
    weight='Bold' if bold else 'Regular'
    style='Sans' if family=='A' else 'Serif'
    return ImageFont.truetype(f'/usr/share/fonts/opentype/noto/Noto{style}CJK-{weight}.ttc',n,index=1)


def packet(idx):
    others=[('tax',1),('account',2),('business',1),('financial',3)]
    if idx%2:others.reverse()
    shift=idx%4
    docs=others[shift:]+others[:shift]
    pos=idx%5
    docs[pos:pos]=[('application',3),('application',2)]
    ref=f'X{idx+1:02}'
    pages=[]
    for j,(kind,n) in enumerate(docs,1):
        for k in range(1,n+1):
            pages.append(dict(packet=ref,company='주식회사 '+COMPANIES[idx]+'기획',family='A' if idx<6 else 'B',
                              pos=len(pages)+1,doc=f'{ref}-{j:02}',kind=kind,ordinal=k,total=n,
                              key=f'{ref}.{len(pages)+1:02}'))
    return pages


def render(page,condition):
    fam=page['family']
    a=fam=='A'
    ink='#20334c' if a else '#46213e'
    soft='#e3efff' if a else '#f9ead8'
    im=Image.new('RGB',(336,470),'white')
    d=ImageDraw.Draw(im)
    def put(x,y,text,n=12,bold=False,c=ink):
        d.text((x,y),text,fill=c,font=font(fam,n,bold))
    kind=page['kind']
    seq=page['ordinal']
    ident=page['doc']
    ref=int(ident[1:3])*100+int(ident[-2:])
    title=TITLES[kind]
    section=SECTIONS[kind][seq-1]
    if a:
        d.rectangle((0,0,335,60),fill=ink)
        put(16,12,title,21,True,'white')
        put(15,73,page['company'],16,True)
        put(215,76,f'참조  K{ref:04}',12)
        d.line((14,108,319,108),fill=ink,width=2)
        put(15,120,section,17,True)
    else:
        d.rectangle((15,14,321,409),outline=ink,width=2)
        put(30,25,'기업 서류    /    가상 표본',11,True)
        put(30,53,title,22,True)
        put(30,101,page['company'],14)
        put(213,101,f'K{ref:04}',13)
        d.rectangle((28,137,308,166),fill=soft)
        put(38,139,section,15,True)
    financial=kind in ('financial','account')
    items=['예치금','외상대금','수수료','매입액','정산액','기타','잔액'] if financial else ['법인명','작성 기준일','관리 기관','확인 항목','담당 부서','신청 구분','접수 상태']
    for j,label in enumerate(items):
        val=f'{(ref+seq*37+j*11)*100:,} 원' if financial else [page['company'],f'2026년 10월 {1+ref%27}일','가상 금융센터',section,'기업지원부','신규 접수','확인 전'][j]
        if a:
            y=159+j*32
            d.rectangle((15,y,110,y+30),fill=soft)
            d.line((15,y+31,318,y+31),fill=ink)
            put(25,y+5,label)
            put(127,y+5,val)
        else:
            x=28+(j%2)*144
            y=180+(j//2)*53
            d.rectangle((x,y,x+133,y+46),outline='#be9a82')
            put(x+6,y+1,label,10)
            put(x+6,y+17,val,11,True)
    put(18,431,'가상 자료',11,True)
    if condition!='absent':
        put(143 if condition=='moved' else 272,429,f"{seq} / {page['total']}",14,True)
    if condition=='blur':im=im.filter(ImageFilter.GaussianBlur(1.8))
    return im


def digest(im):
    return sha256(im.tobytes()).hexdigest()


def freeze():
    from tools.recheck_dataset import image_payload
    from tools.check_dataset import unpack
    old={digest(im) for im in unpack(*image_payload()).values()}
    data=[packet(i) for i in range(12)]
    hashes={}
    for pages in data:
        assert len(pages)==12 and len({p['doc'] for p in pages})==6
        for p in pages:
            hashes[p['key']]={c:digest(render(p,c)) for c in CONDITIONS}
    all_digests=[h for v in hashes.values() for h in v.values()]
    assert len(set(all_digests))==576 and not old.intersection(all_digests)
    FOLDER.mkdir(exist_ok=True)
    content=json.dumps(dict(synthetic=True,packets=data,hashes=hashes),ensure_ascii=False,indent=2)+'\n'
    dest=FOLDER/'manifest.json'
    if dest.exists() and dest.read_text()!=content:raise ValueError('Existing manifest mismatch')
    dest.write_text(content)
    print(len(data),len(hashes),len(all_digests),sha256(content.encode()).hexdigest())


if __name__=='__main__':
    freeze()
