"""Prepare a public PDF for local review. Never overwrite a previous file."""
import argparse,re
from pathlib import Path
from hashlib import sha256
from stage59.data import packet
from stage67.bench import variant
from .plan import spec

def fingerprint(data):
    # PyMuPDF generates new trailer IDs on serialization. All other bytes must match.
    suffix=re.sub(rb'/ID\[<[0-9A-Fa-f]+><[0-9A-Fa-f]+>\](?=>>\s*startxref\s+\d+\s+%%EOF\s*\Z)',
                  b'',data[-512:])
    return sha256(data[:-512]+suffix).digest()

def prepare(root,n,condition):
    s=spec()
    if not 1<=n<=len(s['packets']) or condition not in ('original','jpeg','low','skew'):
        raise ValueError('check packet and condition')
    data=variant(packet(s,s['packets'][n-1],root/'71b'),condition)
    path=root/f'packet71b-{n}-{condition}.pdf'
    if path.exists():
        if fingerprint(path.read_bytes())!=fingerprint(data):
            raise ValueError('기존 파일이 다릅니다. --root 옵션으로 새 폴더를 지정하세요.')
    else:
        with path.open('xb') as f:
            f.write(data)
    return path

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('packet',type=int)
    parser.add_argument('condition',choices=['original','jpeg','skew','low'])
    parser.add_argument('--root',type=Path,default=Path('local'))
    a=parser.parse_args()
    print(prepare(a.root,a.packet,a.condition))
