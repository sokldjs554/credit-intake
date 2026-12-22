"""Fetch the locked public issuer reports only with an explicit CLI command."""
import argparse
from pathlib import Path
import hashlib
import urllib.request
from .reader import trial

def download(folder):
    import json
    from .reader import ROOT
    extra=[(25,r) for r in json.loads((ROOT/'records/25/statements.json').read_text()) if r['scope']=='group']
    for stage,row in trial()+extra:
        path=folder/str(stage)/row['key']
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists():
            data=path.read_bytes()
        else:
            with urllib.request.urlopen(row['url'],timeout=90) as response:
                data=response.read(16000000)
        if hashlib.sha256(data).hexdigest()!=row['sha256']:
            raise ValueError('PDF changed: '+row['key'])
        if not path.exists():
            path.write_bytes(data)
        print(row['key'],'ok')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    download(parser.parse_args().directory)
