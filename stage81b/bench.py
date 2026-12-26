"""Build input PDF and public instructions independently. Only bytes go to inference."""
from pathlib import Path
from hashlib import sha256
import json,sys,fitz,torch
from stage59.data import packet
from stage67.bench import variant
from .engine import setup,compare,Pool
from .plan import jobs

def inputs(s,g,cache,v):
    data=variant(packet(s,g,cache),v)
    src={s['docs'][k]['source'] for k in g}
    if len(src)!=1:
        raise ValueError('different issuers')
    end=min(s['docs'][k]['first'] for k in g)-2
    if end<0:
        return data,None
    with fitz.open(stream=(cache/src.pop()).read_bytes(),filetype='pdf') as f,fitz.open() as out:
        out.insert_pdf(f,from_page=0,to_page=end)
        return data,out.tobytes()

def run(root,dest,dev=False):
    torch.set_num_threads(1)
    tasks=jobs
    if dev:
        from stage81.plan import jobs as tasks
    models=setup(root)
    cache=root/('81' if dev else '81b')
    with Pool() as pool,dest.open('x') as f:
        for v,i,s,g in tasks():
            if dev and (i not in (4,5,8) or v=='repeat'):
                continue
            pdf,notice=inputs(s,g,cache,v)
            r=compare(pdf,models,pool,notice)
            item=dict(group=v,packet=i,input_sha=sha256(pdf).hexdigest(),
                      notice_sha=sha256(notice).hexdigest() if notice else None,**r)
            print(json.dumps(item,separators=(',',':')),file=f,flush=True)
            print(v,i,flush=True)
if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),'--dev' in sys.argv[3:])
