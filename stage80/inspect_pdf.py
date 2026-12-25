"""One local PDF, no answer file required. Compatible with stage72.blind."""
import argparse,json,sys
from pathlib import Path
import fitz,torch
from stage75.engine import export
from .engine import Pool,compare,setup

def run(pdf,root):
    with Pool() as pool:
        r=compare(pdf,setup(root),pool)
        return dict(export(pdf,dict(r,old=r['prior80'])),relation=r['relation'],
                    baseline='79b on warm path',backend=r['backend'],automatic_registration=False)

if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    a=ap.parse_args()
    torch.set_num_threads(1)
    if a.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize PDF')
    print(json.dumps(run(a.pdf.read_bytes(),a.root),indent=2))
