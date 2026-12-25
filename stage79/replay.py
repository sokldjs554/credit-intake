"""Re-read public PDFs for the four missed stage 78 cases. No saved prediction as input."""
from pathlib import Path
import argparse
import torch
from stage59.data import packet
from stage67.bench import variant
from stage78.plan import jobs
from .engine import Pool,compare,setup
from audit79 import development

def run(root):
    torch.set_num_threads(1)
    bundle=setup(root)
    refs={(r['group'],r['packet']):r for r in development('78')[0]}
    failures={'jpeg':[4],'low':[3],'skew':[3,4]}
    count=0
    with Pool() as pool:
        for v,i,s,g in jobs():
            if i!=6 or v not in failures:
                continue
            pdf=variant(packet(s,g,root/'78'),v)
            r=compare(pdf,bundle,pool)
            for key in ('heads','ink','visual','window','prior78','new'):
                if r[key]!=refs[v,i][key]:
                    raise ValueError((v,i,key))
            for j in failures[v]:
                a=r['new'][j-2]
                print(v,i,j,r['prior78'][j-2]['split'],'->',a['split'],a['reason'],a['review'])
                if not a['review'] or not a['split']:
                    raise ValueError('regression')
                count+=1
    if count!=4:
        raise ValueError('missing case')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    run(ap.parse_args().root)
