"""Verify aggregates only. Never read source images or any checkpoint."""
import json
import math
import hashlib
import sys
from pathlib import Path


def require(ok, label):
    if not ok:
        raise ValueError(label)


def audit(reference, report):
    require(report['version']=='41.1' and report['registration'] is False
            and report['independent'] is False, 'scope')
    fresh = reference['fresh']
    n = fresh['n']
    require(n==fresh['balance']['scored'] and n>0,'denominator')
    states = ('correct','wrong','hold')
    result = {}
    for k in ('vit','fp32'):
        d = report[k]
        old = fresh['metrics'][k]
        require(all(type(x) is int and 0<=x<=n for x in d.values()), k+' count')
        before, after = [[d.get(prefix+'_'+s,0) for s in states] for prefix in ('before','after')]
        require(n==d['n']==old['n']==sum(before)==sum(after),k+' denominator')
        require(before==[old[s] for s in states] and d['before_third']==old['calls']['3']
                and report[k+'_reproduced'] is True,k+' baseline')
        require(d['gain']-d['loss']==after[0]-before[0] and
                d['gain']+d['loss']<=d['changed']<=d['recropped'] and
                d['loss']<=before[0] and d['gain']<=n-before[0],k+' transitions')
        require(abs(d['after_third']-d['before_third'])<=d['recropped'],k+' calls')
        require(sum(abs(x-y) for x,y in zip(before,after))<=2*d['changed'],k+' changed')
        result[k]=dict(before=before,after=after,recropped=d['recropped'],
                       applied=bool(d['recropped']),changed=d['changed'],gain=d['gain'],loss=d['loss'])
    require(result['vit']['recropped']==result['fp32']['recropped'],'same input filter')
    strict=report['strict']
    for k,v in strict.items():
        if k!='max_score_delta':
            require(type(v) is int and 0<=v<=n,k)
    require(0<=strict['max_score_delta']<=1,'score difference')
    original=fresh['confidence']['review']['strict']
    cnn,onnx=[[strict.get(k+'_'+s,0) for s in states] for k in ('torch','onnx')]
    require(cnn==[original[s] for s in states] and sum(cnn)==sum(onnx)==n,'strict counts')
    require(abs(cnn[2]-onnx[2])<=strict['decision_changes'],'decision changes')
    if strict['text_changes']==strict['decision_changes']==0:
        require(onnx==cnn,'identical outputs')
    require(report['baseline_ok'] is True,'baseline flag')
    require(math.isclose(original['risk'],cnn[1]/sum(cnn[:2])),'risk')
    require(sum(report['mock_review'].values())==4,'synthetic count')
    passed=sum(onnx[:2])
    return dict(result, n=n, torch=cnn, onnx=onnx, passed=passed,
                risk=onnx[1]/passed if passed else None, hold_rate=onnx[2]/n,
                allowed_wrong=passed//100, allowed_hold=n*55//200,
                limits_met=bool(passed and onnx[1]*100<=passed and onnx[2]*200<=n*55),
                decision_changes=strict['decision_changes'],text_changes=strict['text_changes'],
                max_score_delta=strict['max_score_delta'],recovered=report['recovered'],
                mock_review=report['mock_review'])


if __name__=='__main__':
    reference, report = map(Path,sys.argv[1:])
    require(hashlib.sha256(reference.read_bytes()).hexdigest() ==
            'e968ca421215b2e08ee83f96741403a9fd04614c90f260cb198b114714ffe57d','reference identity')
    print(json.dumps(audit(*(json.loads(p.read_text(encoding='utf-8-sig'))
                             for p in (reference,report))),indent=2))
