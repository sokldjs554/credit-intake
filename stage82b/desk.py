"""Offline review of the saved batch. Never consume truth or auto-confirm a decision."""
from stage81.queue import protected
from .plan import R,VARIANTS
import json,sys

def queue(batch):
    by_packet={r['packet']:r for r in batch}
    q=protected(batch)
    for row in q['review_now']+q['waiting']:
        r=by_packet[row['packet']]
        j=row['right']-1
        info=r['evidence82']['pages']
        keys=('name','code','guide','part')
        row['left_cues']={k:info[j-1][k] for k in keys}
        row['right_cues']={k:info[j][k] for k in keys}
        row['reread']=r['reread'].get(str(j+1))
        row['before']=r['stage82'][j-1]['split']
    return q

if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument('condition',choices=VARIANTS)
    p.add_argument('--input',type=Path,default=R/'output.jsonl')
    args=p.parse_args()
    with args.input.open(encoding='utf8') as f:
        result=queue([r for r in map(json.loads,f) if r['group']==args.condition])
    print(json.dumps(result,ensure_ascii=False,indent=2))
