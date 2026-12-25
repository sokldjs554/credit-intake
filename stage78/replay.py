"""Run live inference for the complete historical JPEG queue and five regressions."""
from pathlib import Path
import argparse
import torch
from stage59.data import packet
from stage67.bench import variant
from stage76.plan import jobs as jobs76
from stage77.plan import jobs as jobs77
from .engine import Pool,compare,setup
from .budget import triage
from audit78 import development


def run(root):
    torch.set_num_threads(1)
    bundle=setup(root)
    cases={(6,'original'):7,(6,'reordered'):6,(6,'jpeg'):7,(6,'low'):7,(8,'jpeg'):5}
    batch=[]
    with Pool() as pool:
        for tag,jobs in [('76',jobs76),('77',jobs77)]:
            refs={(r['group'],r['packet']):r for r in development(tag)[0]}
            for v,i,s,g in jobs():
                if not ((tag=='77' and v=='jpeg') or (tag=='76' and (i,v) in cases)):
                    continue
                pdf=variant(packet(s,g,root/tag),v)
                r=compare(pdf,bundle,pool)
                for key in ('heads','ink','prior77','new'):
                    if r[key]!=refs[v,i][key]:
                        raise ValueError((tag,v,i,key))
                if tag=='76':
                    j=cases[i,v]
                    a=r['new'][j-2]
                    if a['split']!=int(i==8) or not a['review']:
                        raise ValueError('old regression')
                    print(tag,v,i,j,a['reason'],'review',flush=True)
                else:
                    batch.append(dict(r,group=v,packet=i))
                    print('JPEG',i,flush=True)
    q=triage(batch)
    ranks={(a['packet'],a['right']):a['rank'] for a in q['review_now']}
    for key in ((6,5),(9,2)):
        print('packet, right',key,'rank',ranks[key],'capacity',q['capacity'])
    if q['automatic_registration']:
        raise ValueError('unexpected release')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    run(ap.parse_args().root)
