"""Load prior or new observations and replay the frozen release policy."""
from pathlib import Path
import sys
from stage110.audit import read,paths,R as old
from stage116 import audit
from . import plan
from .policy import combine


def report(name,target,write=False):
    if name=='new':
        directory=target
        spec=plan
    elif name=='second':
        name='new'
        directory=audit.R/'new'
        spec=audit.plan
    else:
        directory=audit.R/name
        spec=audit.plan
    path=directory/'trace.jsonl' if name=='new' else (audit.previous.R/'new/trace.jsonl' if name=='trial' else paths(name,old/name)[0])
    rows=read(path)
    lookup={(x['group'],x['packet']):x for x in rows}
    if len(rows)!=len(lookup):
        raise ValueError('duplicate trace')
    def judge(batch,visual,packets):
        group=[lookup[batch['group'],p] for p in packets]
        return combine(batch['rows'],visual,group)
    target.mkdir(exist_ok=True,parents=True)
    audit.report(name,directory,write,test_plan=spec,judge=judge,outdir=target)


if __name__=='__main__':
    if len(sys.argv)>1:
        report(sys.argv[1],Path(sys.argv[2]),'--write' in sys.argv)
    else:
        for name in ('dev94','dev100','dev105','external','trial','second','new'):
            report(name,plan.R/name)
