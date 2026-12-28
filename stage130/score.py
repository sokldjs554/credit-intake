"""Evaluate the actual JS reader in isolated Chromium and check PyTorch parity."""
import base64,json,shutil,sys
from pathlib import Path
from urllib.parse import urlsplit
from statistics import median
import numpy as np
import torch
from playwright.sync_api import sync_playwright
from stage130.packet import LOCK,digest
from stage130.export import Pair
from stage121.vlm import resolve

def summary(truth,out):
    result=list(zip(truth,out,strict=True))
    ok=sum(a==b for a,b in result)
    return dict(correct=ok,over=result.count((0,1)),miss=result.count((1,0)),hold=out.count(None),
                accuracy=round(ok/len(out),5))

def browser(root,work,pw,model,name,packet,with_vlm):
    def serve(route):
        url=urlsplit(route.request.url)
        assert url.netloc=='fixture.test' and route.request.method=='GET'
        path=root/url.path[1:]
        if path.is_file():return route.fulfill(path=path)
        return route.fulfill(status=404,body='')
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    page=browser.new_page()
    page.on('pageerror',lambda err:print('page error',err))
    page.on('console',lambda msg:print(msg.text[:170]) if msg.type=='error' else None)
    page.route('**/*',serve)
    page.goto('https://fixture.test/review.html')
    pdf=work/(name+'.pdf')
    assert digest(pdf.read_bytes())==packet['sha256']
    page.locator('#file').set_input_files(pdf)
    page.wait_for_selector('.work',timeout=120000)
    if with_vlm:
        result=work/(name+'.vlm.json')
        page.locator('#vlm').set_input_files(result)
        page.wait_for_timeout(300);assert page.evaluate("info.vlm?.via==='JSON 연결'")
        for row in json.loads(result.read_bytes())['rows']:
            assert row['decision']==resolve(row)
    info=page.evaluate("info")
    assert info['sha256']==packet['sha256']
    assert all(p['cnn'] is not None for p in info['pairs']),info['pairs'][:1]
    thumbnails=page.evaluate("pages.map(p=>btoa(String.fromCharCode(...p.thumb)))")
    x=torch.tensor(np.stack([np.frombuffer(base64.b64decode(t),np.uint8) for t in thumbnails])).reshape(-1,1,256,192)/255
    with torch.no_grad():
        scores=[float(model.native(x[i:i+2]).item()) for i in range(len(x)-1)]
    delta=max(abs(a-b['cnn']) for a,b in zip(scores,info['pairs'],strict=True))
    assert all((s>=.5)==(p['cnn']>=.5) for s,p in zip(scores,info['pairs'])), delta
    assert delta<1e-4,delta
    predicted=page.evaluate("docs.map(d=>[d.start+1,d.end+1,d.kind])")
    forced=page.evaluate("""spans=>group(pages,pages.map((_,i)=>spans.some(a=>a[0]===i+1))).map(d=>({
      kind:d.kind,asset:d.fields.find(f=>f.label==='자산총계')?.value||null
    }))""",packet['spans'])
    result=dict(sha256=info['sha256'],chromium=browser.version,ocrPages=info['ocr'],elapsed=info['elapsedMs'],
                rows=info['pairs'],maxError=delta,exact=sum(s in predicted for s in packet['spans']),
                predicted=predicted,forced=forced,review=page.evaluate('info.pairs.map(needsReview)'))
    page.on('dialog',lambda d:d.accept())
    page.evaluate("applyPlan('cnn')")
    grouped=page.evaluate("docs.map(d=>[d.start+1,d.end+1,d.kind,d.fields.find(f=>f.label==='자산총계')?.value||null])")
    result.update(cnnDocs=grouped,cnnExact=sum(s in [d[:3] for d in grouped] for s in packet['spans']))
    browser.close()
    return result

def score(result,packet,with_vlm):
    rows=result['rows']
    truth=[int(any(p['right']==s[0] for s in packet['spans'])) for p in rows]
    rule=[p['rule'] for p in rows]
    cnn=[int(p['cnn']>=.5) for p in rows]
    result.update(truth=truth,rule=summary(truth,rule),cnn=summary(truth,cnn),
        cnnOnlyReview=sum(a!=b for a,b in zip(rule,cnn)),
        cnnSilent=sum(a==b and a!=t for a,b,t in zip(rule,cnn,truth)),
        cnnMedianMs=median(p['ms'] for p in rows))
    if with_vlm:
        vlm=[p['vlm']['decision'] for p in rows]
        both=[a if a==b else r for r,a,b in zip(rule,cnn,vlm)]
        result.update(qwen=summary(truth,vlm),hypothetical=summary(truth,both),
                      vlmMedianMs=median(p['vlm']['ms'] for p in rows))
        assert result['review']==[r!=a or r!=b for r,a,b in zip(rule,cnn,vlm)]
    result.update(reviewCount=sum(result['review']),silent=sum(t!=r and not w for t,r,w in zip(truth,rule,result['review'])))
    return result

def run(root,work,with_vlm):
    plan=json.loads(LOCK.read_bytes())
    net=Pair(work/'mobile.pt').eval()
    with sync_playwright() as pw:
        out={}
        for name in ['fresh','related']:
            result=score(browser(root,work,pw,net,name,plan[name],with_vlm),plan[name],with_vlm)
            out[name]=result
            print(name,{k:v for k,v in result.items() if k not in ['rows','sha256']},flush=True)
    gold=list(plan['assetsKRW'].values())
    values=[s['asset'] for s in out['fresh']['forced'][-2:]]
    out['asset']=dict(correct=sum(v and v.replace(',','')==str(t)+'원' or 0 for v,t in zip(values,gold)),
                      hold=sum(not v for v in values))
    out['asset']['wrong']=2-sum(out['asset'].values())
    if with_vlm:LOCK.with_name('scores.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'--cnn-only' not in sys.argv)
