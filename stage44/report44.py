"""Offline Korean report. Inline crops are from the allowlisted synthetic PDFs only."""
import base64
from contextlib import closing
from hashlib import sha256
from html import escape
from io import BytesIO
import json

CASES={'H07':'정상 접수', 'H02':'다른 신청서 혼입', 'H06':'쪽 번호 가림', 'N05':'타사 등록증'}
ROLES={0:'신청서',1:'사업자등록증',2:'재무제표',4:'계좌 내역'}
STATUS={'ok':'근거 일치','format':'유효한 값 없음','count':'행 개수 오류','label':'라벨 오류',
        'source':'쪽 정보 불일치','base':'두 배율 불일치','cnn':'CNN 불일치','crosscheck':'교차 판독 실패'}


def crops(kit,report):
    import pypdfium2 as pdfium
    assets=kit/'pdf42'
    specs=json.loads((assets/'cases.json').read_bytes())
    images={}
    for key in CASES:
        data=(assets/(key+'.pdf')).read_bytes()
        if sha256(data).hexdigest()!=specs[key]['sha256']:
            raise ValueError('fixture changed')
        pages={item['page'] for row in report['rows'] if row['key']==key
               for item in row['packet']['proof']['evidence']}
        with closing(pdfium.PdfDocument(data)) as pdf:
            for page in pages:
                with closing(pdf[page-1]) as pg, closing(pg.render(scale=3)) as bitmap:
                    im=bitmap.to_pil().convert('RGB').crop((56,519,945,632))
                buf=BytesIO()
                im.save(buf,format='PNG')
                images[key,page]=base64.b64encode(buf.getvalue()).decode('ascii')
    return images


def render(report, images):
    a,b=(report['summary'][k] for k in ('baseline','packet'))
    model='합성 대체 모델' if report['surrogate'] else '43.1 ONNX FP32'
    outcome='회귀 검사 통과' if report['regression_pass'] else '검토 필요'
    def action(d):
        if d['rows']:
            return '격리 후 모의 등록' if d['quarantined'] else '모의 등록'
        return '보류'
    rows=[]
    for row in report['rows']:
        old,v=row['baseline'],row['packet']
        key=row['key']
        items=[]
        for e in v['proof']['evidence']:
            page=e['page']
            title=ROLES[e['kind']]
            status=STATUS[e['status']]
            image=images[key,page]
            items.append(f'<figure><figcaption>{title} · {page}쪽 · {status}</figcaption>'
                         f'<img src="data:image/png;base64,{image}" alt="{title} {page}쪽의 기업번호 원문"></figure>')
        issues=' · '.join(escape(x) for x in v['issues']) or '남은 오류 없음'
        verdict='기대 일치' if v['passed'] else '기대 불일치'
        if v['quarantined']:
            issues='모의 검수자가 4쪽부터 시작하는 신청서를 격리함 · '+issues
        if 'footer' in v['issues']:
            issues='쪽 번호 가림으로 분할 단계에서 중단'
        if key=='N05' and 'field:company' in v['issues']:
            issues='신청인과 등록증의 기업 정보 불일치 · '+issues
        display=''.join(items)
        opened=' open' if row['repeat']==1 and key=='H07' else ''
        rows.append(f"""<details{opened}><summary><strong>{CASES[key]}</strong> · {row['repeat']}회차
        <span>{action(old)} → {action(v)} · {verdict}</span></summary>
        <p>{issues}</p><div class="grid">{display}</div>
        <p>PDF 분석 {row['analysis_ms']/1000:.2f}초 · 검수 및 모의 처리 포함 {v['total_ms']/1000:.2f}초</p></details>""")
    blind=any(x.get('controls',{}).get('common_error_undetected') for x in report['rows'])
    risk='같은 오답을 네 서류와 두 OCR에 함께 넣으면 통과했습니다.' if blind else '공통 오류 대조군을 확인하세요.'
    controls='두 번 모두 12종 차단' if report['controls_pass'] else '미완료 또는 차단 실패'
    return """<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>기업번호 검수 기록 · 44</title><style>
body{background:#fff9f1;color:#211348;margin:0 auto;max-width:970px;padding:5vw;font:17px/1.6 system-ui;word-break:keep-all}
b,small{color:#a83714}h1{font-size:clamp(2rem,4vw,3.4rem);line-height:1.22;letter-spacing:-.045em}
header{border-top:4px solid;padding:1rem 0}aside{background:#2f1967;color:white;padding:1.3rem}
aside strong{display:block;font-size:2rem}details{border-top:1px solid;padding:1rem 0}
summary{cursor:pointer}span{float:right;color:#4422a1}figure{margin:0}img{width:100%;display:block}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:1rem}p{overflow-wrap:anywhere}figcaption{margin:.35rem 0}
@media(max-width:680px){.grid{grid-template-columns:1fr}span{float:none;display:block}}
</style>""" + f"""<header><b>합성 PDF · 저장된 로컬 실행 기록 · {model}</b>
<h1>네 서류의 기업번호가<br>같은 회사를 가리키는가?</h1>
<p>두 OCR이 읽은 기업번호를 서류별로 대조합니다. 판독이 일치해도 다른 필수 검사에서 문제가 발견되면 보류합니다.</p></header>
<aside>{outcome} · 기대 동작 일치 횟수<strong>{a['passed']}/8 → {b['passed']}/8</strong>
모의 등록 {b['writes']}건 · 보류 {b['held']}건 · 기대와 다른 등록 {b['wrong_writes']}건</aside>
<p>합성 PDF 4종을 각각 두 번 읽었습니다. 같은 판독 결과에 이전 전량 보류 기준과 새 서류 대조 기준을 적용했습니다.
아래 항목을 열면 원문과 검수 결과가 보입니다.</p>{''.join(rows)}
<h2>검수 범위</h2><p>정상 판독에 결함을 넣은 검사 · {controls}. {risk}
실제 사업자등록번호 검증이나 금융기관 전산 연동을 수행하지 않았습니다.</p></html>"""
