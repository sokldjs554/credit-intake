"""Build stage 13 from the exact submitted probabilities and locally measured title evidence."""
import nbformat as nb
import json, base64, html
from hashlib import sha256
from io import BytesIO
from tools.checks import fixtures
from tools.prepare_titles import pages, R, BOX, ROOT

def pack():
    sub=json.loads((R/'12/submission.json').read_text())
    evidence=json.loads((R/'13/titles.json').read_text())['evidence']
    unique={}
    for g,row in zip(fixtures()[6:],sub['conditions']['recorded']['rows']):
        labels={(a,b):k for a,b,k in row['truth']}
        for p in row['predictions']:
            a,b=p['span']
            key=g[a-1]['doc']
            v=(labels[(a,b)],p['pred'],p['probability'])
            prior=unique.setdefault(key,v)
            assert prior[:2]==v[:2] and max(abs(x-y) for x,y in zip(prior[2],v[2]))<1e-5
    assert len(unique)==7
    for i,p in enumerate(sub['unsupported']['rows'],1):
        unique[f'U{i}']=(-1,p['pred'],p['probability'])
    assert set(unique)==set(evidence)
    rows=[dict(key=k,target=y,baseline=b,probability=p,readings=[v['text'] for v in evidence[k]['views']])
          for k,(y,b,p) in unique.items()]
    return dict(rows=rows,inputs={k:sha256((R/k).read_bytes()).hexdigest() for k in
        ['12/submission.json','12/unknown.json','13/titles.json']})

def evidence_page(rows):
    images=pages()
    raw=json.loads((R/'13/titles.json').read_text())['evidence']
    names=['기업 여신 신청서','사업자등록증','재무제표','납세증명서','거래내역서']
    cards=[]
    for row in sorted(rows,key=lambda r:({'U3':0,'r2B':1}.get(r['key'],2),r['key'])):
        key=row['key']
        im=images[key]
        assert sha256(im.tobytes()).hexdigest()==raw[key]['pixels']
        buf=BytesIO()
        im.crop(BOX).save(buf,'PNG')
        img=base64.b64encode(buf.getvalue()).decode()
        p=row['probability']
        top=names[p.index(max(p))]
        decision='보류' if row['baseline']==-1 else '오통과' if row['target']==-1 else '정답'
        title='미지원' if row['target']==-1 else names[row['target']]
        ocr='<br>'.join(html.escape(t) for t in row['readings'])
        cards.append(f"""<article><b>{key}　{title}</b> <em>{decision}</em>
        <img alt="{key} 원문 제목" src="data:image/png;base64,{img}">
        <strong>모델 1순위　{top}　{max(p):.2%}</strong><p>OCR · 2배 / 3배</p>{ocr}</article>""")
    return """<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>기업 여신 서류 분류 검증</title>
<style>
body{background:#fff6e8;color:#21163b;font:16px/1.6 system-ui,sans-serif;max-width:940px;margin:auto;padding:4vw;word-break:keep-all}
h1{text-wrap:balance;letter-spacing:-.05em;line-height:1.25;font-size:clamp(26px,5vw,42px)}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:18px}
article{padding:20px;background:white;border:1px solid #ebd8b9;border-radius:16px}
article:nth-child(-n+2){border-color:#c64621}
em{float:right;color:#922005;font-weight:bold;font-style:normal}
img{width:100%;max-width:317px;display:block;margin:17px 0}p{margin-bottom:0;color:#5c4075}strong{color:#3733a8}
</style><body><header>기업 여신 서류 접수　/　12단계 · 합성 개발 자료</header>
<h1>시설 점검표가 납세증명서로 통과한 이유</h1>
12단계 분류기는 이미지 특징으로 고른 1순위의 확률이 80% 이상이면 통과시켰습니다.
시설 점검표는 이 기준을 넘고, 사업자등록증은 정답이 1순위인데도 보류됐습니다.
아래 두 줄은 같은 원문을 2배와 3배로 확대해 Tesseract로 읽은 제목입니다.
12단계 판정에는 이 제목을 사용하지 않았습니다.
<p>지원 문서 원본 7건 중 정답 6건, 보류 1건 · 미지원 3건 중 오통과 1건<br>
저장된 Kaggle 분류 결과와 로컬 OCR 기록입니다. 원본별로 한 번씩 표시합니다.</p><br>
<section>"""+''.join(cards)+"""</section></body></html>"""

def build():
    fixture=pack()
    n=nb.v4.new_notebook(metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'language_info':{'name':'python'},'kaggle':{'accelerator':'none','isInternetEnabled':False}})
    def cell(text,md=False):
        c=(nb.v4.new_markdown_cell if md else nb.v4.new_code_cell)(text.strip())
        c.id='title-'+str(len(n.cells)+1)
        n.cells.append(c)
    cell('''# 1. 먼저 실행하세요 · CPU / 인터넷과 추가 파일 불필요
import os
from pathlib import Path
if Path('/kaggle/working').is_dir():
    os.chdir('/kaggle/working')
print("1번 완료 · 다음 코드 셀의 세 곳을 작성하세요.")
print("12단계 분류 결과와 Tesseract로 읽은 제목이 내장돼 있습니다.")''')
    cell("""## 2. 분류기의 확률과 원문 제목을 대조하기

사업자등록증은 1순위가 정답인데도 69.15%라서 보류됐고, 시설 점검표는 납세증명서 84.70%로 잘못 통과했습니다. 같은 확률 기준을 올리거나 내리는 것만으로 두 문제를 동시에 고칠 수 없습니다.

아래 첫 줄 %%writefile을 유지하세요. 세 함수에서 공백을 정리하고, 두 OCR 결과가 같은 제목인지 확인하고, 그 제목이 모델 1순위와 일치할 때만 통과시키세요. 문서 ID나 특정 점수로 분기하지 마세요. 미지원·충돌·누락은 보류합니다. 2번을 수정하면 2번부터 재실행하세요.""",True)
    cell('%%writefile title_stage13.py\n'+(ROOT/'templates/title_review.py').read_text())
    cell("""## 3. 세 방법을 비교하기

분류기만 사용한 결과, 제목만 사용한 결과, 두 결과를 대조한 판정을 비교합니다. 지원 원본 7건의 정답·오분류·보류를 세고, 미지원 3건의 오통과는 따로 셉니다. 제목 단서를 제거했을 때 정상 문서를 얼마나 많이 보류하는지도 확인하세요.

같은 개발 문서를 중복 없이 집계합니다. 저장한 12단계 확률과 같은 원문의 2배·3배 OCR을 사용합니다. 이 셀에서 직접 작성한 정책과 평가를 실행합니다. OCR 재실행이나 CNN 재학습은 포함하지 않습니다. 두 배율은 같은 원문과 엔진을 사용하므로 오류가 함께 날 수 있습니다. 독립 평가용 자료는 포함하지 않았습니다.

**검사 및 비교 완료**가 나오면 이번 실행의 title-local-…zip만 보내세요. 노트북도 세션 종료 전에 비공개로 저장하세요.""",True)
    cell('# 3. 검사와 비교 · 그대로 실행하세요\n'+(ROOT/'tools/check_titles.py').read_text()+
         '\nrun_titles(Path.cwd(),'+repr(fixture)+')')
    nb.validate(n)
    nb.write(n,ROOT/'notebooks/13-title.ipynb')
    (R/'12/evidence.html').write_text(evidence_page(fixture['rows']))

if __name__=='__main__':
    build()
