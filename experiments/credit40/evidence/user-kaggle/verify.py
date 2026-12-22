"""Recompute summaries from uploaded rows without loading a model."""
from pathlib import Path
import json, hashlib, math, statistics, collections, re, io, base64, zipfile
here=Path(__file__).resolve().parent
root=here.parents[1]
def require(cond,reason):
    if not cond:raise ValueError(reason)
def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def p95(nums):
    return statistics.quantiles(nums,n=100,method='inclusive')[94]
def check_payload(notebook,files):
    src=''.join(''.join(c['source']) for c in read(root/notebook)['cells'])
    raw=base64.b64decode(re.search("unpack\\('([A-Za-z0-9+/=]+)'",src).group(1))
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in files:
            require(z.read(name)==(root/'serving'/name).read_bytes(),name+' differs')
def verify(t,v):
    require(t['synthetic'] is True and v['synthetic'] is True,'expected synthetic experiments')
    require(t['sha']==hashlib.sha256((root/'serving/synthetic.onnx').read_bytes()).hexdigest(),'model mismatch')
    check_payload('triton40.ipynb',['synthetic.onnx','triton40.py','synthetic.npz'])
    check_payload('recovery/vllm40-2.ipynb',['vlm40.py','H07.png','N01.png','N05.png','samples.json'])
    require(v['weights_verified'] is True and v['revision']=='66285546d2b821cf421d4f5eb2576359d3770cd3','weight metadata')
    r=t['rows']
    require(t['warmups']==5 and t['unique_crops']==12 and [a['idx'] for a in r]==list(range(12))*3,'Triton count')
    require(all(0<=a['delta']<=t['atol'] and all(0<a[k]<math.inf for k in ('http','ort')) for a in r),'output/latency')
    for k in ('ort','http'):
        xs=[a[k] for a in r]
        vals=[statistics.median(xs),p95(xs)]
        require(len(t['ms'][k])==2 and all(math.isclose(x,y,abs_tol=1e-9) for x,y in zip(vals,t['ms'][k])),k+' summary')
        print(k,vals)
    print('max delta',max(a['delta'] for a in r),'median paired difference',statistics.median(a['http']-a['ort'] for a in r),'HTTP slower',sum(a['http']>a['ort'] for a in r))
    require([a['warmup'] for a in v['rows']]==[True]+[False]*6,'warmup')
    runs=v['rows'][1:]
    require([a['case'] for a in runs]==['H07','N01','N05']*2 and v['distinct']==3 and v['n']==6,'vLLM count')
    require(all(type(a['correct']) is bool and 0<a['ms']<math.inf for a in runs),'vLLM row')
    require(sum(a['correct'] for a in runs)==v['correct'],'correct count')
    ms=[a['ms'] for a in runs]
    require(math.isclose(statistics.median(ms),v['p50_ms'],abs_tol=1e-9),'vLLM median')
    print('generate',v['correct'],len(ms),statistics.median(ms),min(ms),max(ms),'ms')
if __name__=='__main__':verify(read(here/'triton40-user.json'),read(here/'vllm40-user.json'))
