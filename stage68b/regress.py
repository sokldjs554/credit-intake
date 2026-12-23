"""Replay 67 and 68A native PDF pairs using the cached 67 model scores."""
from stage68b.policy import structure,decide
from stage68.plan import jobs as first
from stage67.plan import jobs as older
from stage68.plan import R
from stage59.data import packet
from stage64.data import read
from audit60 import rows
from pathlib import Path
import sys,json


def generate(root,out):
    for jobs,stage,file in [(older,'67','dev.jsonl'),(first,'68','output.jsonl')]:
        stream=[r for r in rows(R/file) if r['group'] in ('original','reordered')]
        selected=(p for p in jobs() if p[0] in ('original','reordered') and len(p[3])>1)
        for (v,i,s,g),r in zip(selected,stream,strict=True):
            if v!=r['group'] or i!=r.get('packet',r.get('i')):
                raise ValueError('wrong regression packet')
            extra=structure(read(packet(s,g,root/stage))[1])
            print(json.dumps(dict(stage=stage,group=v,packet=i,structure=extra)),file=out,flush=True)


if __name__=='__main__':
    generate(Path(sys.argv[1]),sys.stdout)
