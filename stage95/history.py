"""Verify the earlier snapshot without overwriting the optimized modules."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import sys,subprocess,json,shutil

def check():
    base=Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as folder:
        for name,expected in json.loads((base/'records/82/digests.json').read_bytes()).items():
            src=base/'records/95/history'/(name+'.orig')
            if not src.exists():src=base/name
            if sha256(src.read_bytes()).hexdigest()!=expected:raise ValueError(name)
            dest=Path(folder)/name
            dest.parent.mkdir(exist_ok=True,parents=True)
            try:
                dest.hardlink_to(src)
            except OSError:
                shutil.copyfile(src,dest)
        for src in [base/"records/64/splits.csv",*(base/"records").glob("*/plan.json")]:
            dest=Path(folder)/src.relative_to(base)
            if not dest.exists():
                dest.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(src,dest)
        shutil.copyfile(base/"records/82/digests.json",Path(folder)/"records/82/digests.json")
        subprocess.run([sys.executable,'-BS','check82.py'],cwd=folder,check=True)
if __name__=='__main__':check()
