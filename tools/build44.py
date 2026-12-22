"""Package the offline evaluator. No weights, user reports or document inputs."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
from hashlib import sha256

root=Path(__file__).resolve().parents[1]
files=[root/'stage44'/n for n in ('run44.py','proof44.py','controls44.py','report44.py',
                                'README.txt','START-44.cmd')]
files.extend([root/'pdf421/paired.py',root/'records/44/protocol.md'])
target=Path(sys.argv[1])
with ZipFile(target,'w') as archive:
    for f in files:
        data=f.read_bytes().replace(b'\r\n',b'\n')
        if f.suffix in ('.cmd','.txt'):
            data=data.replace(b'\n',b'\r\n')
        if f.suffix=='.txt':
            data=b'\xef\xbb\xbf'+data
        archive.writestr(ZipInfo('credit44/'+f.name),data,compress_type=ZIP_DEFLATED)
with ZipFile(target) as archive:
    if archive.testzip() or len(archive.namelist())!=len(files):
        raise ValueError('invalid archive')
print(target.stat().st_size,sha256(target.read_bytes()).hexdigest())
