from .audit import run
from .vlm import resolve,summarize
from .plan import R
from .signals import packets,inputs
from .policy import predict,assess
import json


def verify():
    run()
    a=json.loads((R/'vlm.json').read_bytes())
    if summarize(a['rows'])!=a['scores'] or any(r['combined']!=resolve(r) for r in a['rows']):
        raise ValueError('VLM drift')
    if len(a['rows'])!=49:raise ValueError('missing pair')
    for v,i,s,g,args in packets('121'):
        if v!='original':break
        if i!=7:continue
        rows,x=inputs(*args)
        for r,z in zip(rows,x,strict=True):r['p121']=predict(z)
        ref=json.loads((R/'example7.json').read_bytes())
        if assess(rows,**json.loads((R/'threshold.json').read_bytes()))!=ref['boundaries']:
            raise ValueError('example drift')
    print('VLM and example replay verified')


if __name__=='__main__':verify()
