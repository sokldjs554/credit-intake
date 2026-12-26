"""Read-only audit. Deep mode additionally refits risk and checks the learned tensors."""
import sys,json
from . import plan,audit,challenge,vlm
from .data import batches
from .risk import review


def verify(deep=False):
    root=plan.R
    a=audit.report()
    b=challenge.run()
    if a['all']['n']!=245:raise ValueError('lost gaps')
    seen=set()
    from stage120b import plan as extra
    for module in (plan,extra):
        for d in module.spec()['docs'].values():
            if d['max_prior']>=.94 or seen.intersection(d['pixels']):raise ValueError('overlap')
            seen.update(d['pixels'])
    for v,i,s,g,args in batches('120'):
        if i==9 and v=='original':
            example=json.loads((root/'example9.json').read_bytes())
            if example['boundaries']!=review(*args):raise ValueError('single mismatch')
    data=json.loads((root/'vlm.json').read_bytes())
    for name in ('119','120'):
        obj=data[name]
        if vlm.score(obj['rows'],name)!=obj['scores']:raise ValueError('VLM drift')
    first=data['120']['rows'][0]
    live=json.loads((root/'live.json').read_bytes())
    if not live['match'] or live['scores']!=first['adapted_bf16'] or live['top']!=first['adapted_top']:
        raise ValueError('adapter replay mismatch')
    if deep:
        import torch
        from .fit import fit
        from .lora import Adapter
        from .vit import Pair
        cfg=json.loads((root/'risk.json').read_bytes())
        learned=fit()
        for k in cfg:
            if k!='weights' and cfg[k]!=learned[k]:raise ValueError('calibration changed')
        if any(abs(x-y)>1e-5 for x,y in zip(cfg['weights'],learned['weights'],strict=True)):
            raise ValueError('weights changed')
        for n,m in [('vit',Pair()),('adapter',Adapter())]:
            m.load_state_dict(torch.load(root/(n+'.pt'),weights_only=True,map_location='cpu'))
            if not all(torch.isfinite(p).all() for p in m.parameters()):raise ValueError('bad model')
    print('verified',a['all']['n'],b['all']['n'],len(data['120']['rows']))


if __name__=='__main__':
    verify('--deep' in sys.argv)
