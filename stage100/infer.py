"""Two queues share the same OCR and split proposals. No reference spans used."""
import json
from itertools import groupby
from pathlib import Path
from time import perf_counter
from stage95.risk import load as prior
from .ranker import load
from .policy import route,select

def process(source,out):
    model,old=load(),prior()
    with Path(source).open() as f,Path(out).open('x') as target:
        for v,g in groupby(map(json.loads,f),lambda x:x['group']):
            batch=list(g)
            t=perf_counter()
            rows=route(batch,model,old)
            ms=round(1000*(perf_counter()-t),4)
            packet_ms=[(x['packet'],x['ms']) for x in batch]
            picks=select(rows,2) if v=='original' else []
            print(json.dumps(dict(group=v,rows=rows,picks=picks,packet_ms=packet_ms,
                                  scheduling_ms=ms)),file=target)

if __name__=='__main__':
    import sys
    process(*sys.argv[1:])
