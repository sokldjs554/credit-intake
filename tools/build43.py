"""Copy only the approved code and instructions. The previous local kit supplies all assets."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from hashlib import sha256
import sys

root=Path(__file__).resolve().parents[1]
def build(path):
    files=[root/'stage43'/n for n in (
        'start43.py','recovery43.py','test_recovery43.py','inputs.py','compare43.py','memory43.py','pdf43.py','synthetic43.py',
        'START-43.cmd','PDF-ONLY-43.cmd','README.txt','test43.py')]
    files.extend([root/'pdf421'/n for n in ('paired.py','replay.py')])
    files.append(root/'records/43/protocol.md')
    with ZipFile(path,'w',compression=ZIP_DEFLATED) as package:
        for f in files:
            data=f.read_bytes().replace(b'\r\n',b'\n')
            if f.suffix in ('.cmd','.txt'):
                data=data.replace(b'\n',b'\r\n')
            if f.suffix=='.txt':
                data=b'\xef\xbb\xbf'+data
            package.writestr('credit431/'+f.name,data)
    with ZipFile(path) as package:
        if package.testzip() is not None or len(package.namelist())!=len(files):
            raise ValueError('archive')
    print(path.stat().st_size,sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':
    build(Path(sys.argv[1]))
