"""Check the aggregate only, without loading any raw financial page."""
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]

def require(condition,where):
    if not condition:
        raise ValueError(where)

def check_policy(a,n):
    correct,wrong,hold=[a[k] for k in ('correct','wrong','hold')]
    require(all(type(v) is int and v>=0 for v in (correct,wrong,hold)), 'counts')
    require(correct+wrong+hold==n==a['n'],'denominator')
    passed=n-hold
    require(math.isclose(a['hold_rate'],hold/n),'hold rate')
    require((a['risk'] is None) if not passed else math.isclose(a['risk'],wrong/passed),'risk')
    require(a['limits_met'] is bool(passed and wrong*100<=passed and hold*200<=n*55),'limits')

def verify(r):
    files=[*(ROOT/'stage42').glob('*.py'), ROOT/'local41/check.py',ROOT/'serving/digits41.py',ROOT/'records/42/protocol.md']
    hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    hashes['__init__.py']=hashlib.sha256(b'').hexdigest()
    require(hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()==r['code'],'code')
    require(r['complete'] and r['version']=='42.0' and not r['auto_registration'],'execution')
    require(not r['private_images_exported'],'export flag')
    s=r['selection']
    f=r['fresh']
    n=f['n']
    b=s['balance']
    require(n==b['scored'] and s['pages']==f['pages']<=s['candidates']<=512,'sample')
    require(n+b['duplicates']+b['unscorable']==b['targets'] and sum(s['unscorable'].values())==b['unscorable'],'balance')
    require(r['training']['n']==1164+1216 and len(r['training']['loss'])==4,'training')
    require(sum(r['diagnostic']['first_reason'].values())==1179,'prior')
    check_policy(r['gate'],1179)
    for key,v in f['raw'].items():
        require(v['correct']+v['wrong']+v['hold']==n and math.isclose(v['edits']/v['chars'],v['cer']),key)
        require(0<v['p50_p95_ms'][0]<=v['p50_p95_ms'][1],'time')
        if key in f['paired']:
            a=f['paired'][key]
            orig=f['raw']['vit' if key=='vit_more' else 'fp32']
            require(a['n']==n and orig['correct']==a['before'] and a['after']==v['correct'],'pair')
            require(a['before']+a['gain']-a['loss']==a['after'],'transitions')
        if key in f['review']:
            q=f['review'][key]
            for mode in ('budget','fixed'):
                t=q[mode]
                check_policy(t,n)
                require(t['correct']<=v['correct'] and t['wrong']<=v['wrong'],key+' eligibility')
            cal=q['calibration']
            require(sum(a['n'] for a in cal['bins'])==n,'bins')
            require(math.isclose(sum(abs(a['score']-a['observed'])*a['n'] for a in cal['bins'])/n,cal['ece']),'ece')
    q=f['review']
    u=q['ranked']
    v=q['fp32']
    require(r['checks']==dict(budget_wrong_change=u['budget']['wrong']-v['budget']['wrong'],
        fixed_pass=u['fixed']['limits_met'],budget_pass=u['budget']['limits_met'],
        same_holds=u['budget']['hold']==v['budget']['hold']),'summary')
    p=r['pdf']
    rows=p['rows']
    require(len(rows)==8 and p['completed'] and p['model']=='40 FP32','pdf')
    require({(a['key'],a['repeat']) for a in rows}=={(k,i) for k in ('H07','H02','H06','N05') for i in (1,2)},'pdf pairs')
    require(p['all_expected']==r['pdf_pass']==all(a['expected_outcome'] for a in rows),'pdf flag')
    require(all(a['rows']==0 for a in rows if a['after']!='ready'),'held writes')
    return {'n':n,'repeat':s['repeat_selection'] or r['repeat_policy'],
        'budget':{key:(a['budget']['wrong'],a['budget']['hold']) for key,a in q.items()},
        'pdf_ok':sum(a['expected_outcome'] for a in rows)}

if __name__=='__main__':
    print(verify(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))))
