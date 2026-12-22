"""Read only verified ORAND archive members into memory. No external file extraction."""
import json, hashlib, io, tarfile, subprocess, sys, contextlib, argparse, os, time
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
D=Path(__file__).resolve().parent
R=D/'run'
L=R/'logs'
M=R/'models'
BASE=Path('records/29')
def sha(b):return hashlib.sha256(b).hexdigest()
def log(o):print(o,flush=True)
def verify(cond,msg):
    if not cond:raise RuntimeError(msg)
def archive():
    expected='7c4b3d9e820bbcdfd291f5679b74013bd055b4f771dc64ebd8b8ce599ff4a61a'
    src=D/'ORAND-CAR-2014.tar.gz'
    if src.exists():raw=src.read_bytes()
    else:
        log('ORAND-CAR 2014 다운로드 중 (204 MB)')
        raw=subprocess.check_output(['curl','-fLsS','--retry','3','--connect-timeout','25','--max-time','900','https://www.orand.cl/orand_car/ORAND-CAR-2014.tar.gz'])
    log(('archive bytes / sha256', len(raw), sha(raw)))
    verify(sha(raw)==expected,'ORAND SHA256 mismatch')
    files={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tf:
        for ent in tf:
            if not ent.isfile() or not ent.name.endswith(('.png','_gt.txt')):continue
            name=ent.name.removeprefix('./').removeprefix('ORAND-CAR-2014/')
            verify(name not in files and ent.size<8000000, 'invalid archive member')
            files[name]=tf.extractfile(ent).read()
    return files
def install(files):
    from credit29 import data
    original=data.rows
    class Memory:
        def __init__(self,name=''):self.name=name
        def __truediv__(self,name):
            path=self.name+'/'+name if self.name else name
            if path.endswith('.png'):return io.BytesIO(files[path])
            return Memory(path)
        def read_text(self):return files[self.name].decode()
        def glob(self,mask):
            assert mask=='*.png'
            return [Path(k) for k in files if k.startswith(self.name+'/') and k.endswith('.png')]
    @lru_cache(maxsize=4)
    def rows(root,part,bank):return list(original(Memory(),part,bank))
    data.rows=rows
def main():
    os.umask(0o077)
    for p in M,L:p.mkdir(parents=True,exist_ok=True)
    import torch,numpy,cv2
    from credit29 import data,train
    log(('versions',sys.version.split()[0], torch.__version__,numpy.__version__,cv2.__version__))
    ref=json.loads((BASE/'freeze.json').read_text())
    verify(sha(Path('records/27/noise.pt').read_bytes())==ref['models']['noise']['sha256'],'initial weight mismatch')
    install(archive())
    s=data.prepare('ORAND',M)
    verify(s==json.loads((BASE/'split.json').read_text()),'split mismatch')
    (L/'split.json').write_text(json.dumps(s,indent=2))
    log(('split verified',s['counts'],s['fingerprint']))
    for name in ('rawaug','res'):
        cfg=json.loads((BASE/(name+'.jsonl')).read_text().splitlines()[0])['config']
        cfg.update(root='ORAND',cache=M)
        dest=L/(name+'.jsonl')
        if dest.exists() and (M/(name+'.pt')).exists():
            last=json.loads(dest.read_text().splitlines()[-1])
            if last.get('sha256')==sha((M/(name+'.pt')).read_bytes()):
                log(name+' checkpoint verified');continue
        class Tee:
            def write(self,x):fh.write(x);sys.__stdout__.write(x)
            def flush(self):fh.flush();sys.__stdout__.flush()
        with dest.with_suffix('.partial').open('w') as fh,contextlib.redirect_stdout(Tee()):
            train.train(argparse.Namespace(**cfg))
        dest.with_suffix('.partial').replace(dest)
    from compare_local import freeze_compare
    freeze_compare(R)
if __name__=='__main__':main()
