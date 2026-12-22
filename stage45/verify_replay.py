"""Audit a privately run replay without overwriting the released records."""
import argparse
from pathlib import Path
import json
import audit_transfer as audit

def check(vlm=None,packets=None):
    account={}
    def match(original,replay,keys,outputs):
        def index(rows):
            values={tuple(r[k] for k in keys):r for r in rows}
            if len(values)!=len(rows):
                raise ValueError('duplicate input')
            return values
        base=index(audit.rows(original))
        new=index([json.loads(line) for line in Path(replay).read_text(encoding='utf8').splitlines()])
        if set(base)!=set(new):
            raise ValueError('incomplete, added or missing samples')
        return {f:sum(new[k][f]!=base[k][f] for k in base) for f in outputs}
    if vlm:
        account['vlm']=match('45/vlm.jsonl',vlm,['key','mode'],['raw','values','revision'])
    if packets:
        account['packets']=match('46/results.jsonl',packets,['packet','variant'],
                                 ['truth','baseline','title','visual','combined','proposed_ranges','registration'])
    return account

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--vlm')
    parser.add_argument('--packets')
    args=parser.parse_args()
    result=check(args.vlm,args.packets)
    if not result:
        parser.error('provide --vlm or --packets')
    print(json.dumps(result,indent=2))
    raise SystemExit(int(any(any(r.values()) for r in result.values())))
