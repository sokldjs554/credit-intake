"""Recompute stage 11 metrics and replay the student's saved source on CPU."""
from hashlib import sha256
from pathlib import Path
from statistics import median
import json, math, shutil, sys, zipfile
from tools.check_quant import run_quant
from tools.recheck_packet import ROOT, frozen, network, normalized
from tools.check_dataset import unpack
from tools.checks import fixtures
from data.pairs import make_pairs
from models.footer import fuse, footer_features
from models.recovery import batch_hints
from serving.export_packet import PacketBoundary, export_onnx, ort_logits

def audit(v, groups):
    assert v['stage']=='quant-v1' and v['synthetic'] is True
    assert (v['calibration'],v['development'])==('r1','r2')
    assert (v['positions'],v['unique_pairs'],v['packets'],v['conv_qdq'])==(65,22,6,20)
    assert (v['timing_pages'],v['warmups'],v['threads'])==(5,3,2)
    keys=[(i,j,label,rel) for i,g in enumerate(groups[6:],1)
          for j,(_,_,label,rel) in enumerate(make_pairs(g),2)]
    assert set(v['results'])=={'recorded','missing'}
    for condition,case in v['results'].items():
        rows=case['rows']
        assert [(r['packet'],r['right_page'],r['target'],r['relation']) for r in rows]==keys
        diffs=[abs(r['fp32']-r['int8']) for r in rows]
        assert all(map(math.isfinite,diffs)) and max(diffs)==case['max_delta']
        assert all(r['flip']==((r['fp32']>=0)!=(r['int8']>=0)) for r in rows)
        assert sum(r['flip'] for r in rows)==case['flips']
        for k in ('fp32','int8'):
            wrong=[r for r in rows if (r[k]>=0)!=r['target']]
            misses=sum(r['target'] for r in wrong)
            assert case['stats'][k]==dict(missed=misses,extra=len(wrong)-misses,
                                        exact=6-len({r['packet'] for r in wrong}))
        print(condition,case['stats'],'flips',case['flips'])
    latency=v['latency']
    for k in ('fp32','int8'):
        t=latency[k]['raw_ms']
        assert len(t)==30 and all(math.isfinite(x) and x>0 for x in t)
        assert median(t)==latency[k]['median_ms'] and sorted(t)[28]==latency[k]['p95_ms']
        print(k,'ms',median(t),sorted(t)[28])
    a,b=(latency[k]['raw_ms'] for k in ('fp32','int8'))
    metrics={'int8_faster_rounds':sum(x>y for x,y in zip(a,b)),
             'size_reduction_pct':100*(1-v['model_bytes']['int8']/v['model_bytes']['fp32']),
             'median_reduction_pct':100*(1-median(b)/median(a)),
             'p95_reduction_pct':100*(1-sorted(b)[28]/sorted(a)[28])}
    print(metrics,flush=True)
    return metrics

def replay(cache):
    cache.mkdir(parents=True,exist_ok=True)
    sample,prev,raw=frozen()
    groups=fixtures()
    src=ROOT/'serving/quantize_packet.py'
    sub=json.loads((ROOT/'records/11/submission.json').read_text())
    digest=sha256(src.read_bytes()).hexdigest()
    assert digest==sub['source_sha256']
    inputs=dict(prev['inputs'],export=prev['source_sha256'],
                ocr=sha256((ROOT/'records/07/inputs.json').read_bytes()).hexdigest())
    assert inputs==sub['inputs'] and prev['onnx_sha256']==sub['model_sha256']['fp32']
    checks={'submission':audit(sub,groups)}
    shutil.copyfile(src,cache/'quant_stage11.py')
    run_quant(cache,globals(),sample,raw,groups,inputs)
    with zipfile.ZipFile(cache/f'quant-local-{digest[:8]}.zip') as z:
        assert z.testzip() is None and z.read('serving/quantize_packet.py')==src.read_bytes()
        local=json.loads(z.read('validation.json'))
    checks['local']=audit(local,groups)
    for k in ('fp32','int8'):
        path=cache/f'packet11-{k}.onnx'
        assert local['model_sha256'][k]==sha256(path.read_bytes()).hexdigest()
        assert local['model_bytes'][k]==path.stat().st_size
    checks['hash_match']={k:local['model_sha256'][k]==sub['model_sha256'][k] for k in ('fp32','int8')}
    checks['size_match']=local['model_bytes']==sub['model_bytes']
    checks['comparisons']={}
    for c,case in sub['results'].items():
        for k in ('fp32','int8'):
            pairs=[(r[k],s[k]) for r,s in zip(case['rows'],local['results'][c]['rows'])]
            checks['comparisons'][c+'_'+k]=dict(max_abs_delta=max(abs(a-b) for a,b in pairs),
                changed=sum((a>=0)!=(b>=0) for a,b in pairs))
    print(checks['comparisons'],checks['hash_match'])
    local['audit']=checks
    (cache/'recheck11.json').write_text(json.dumps(local,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    replay(Path(sys.argv[1]).resolve())
