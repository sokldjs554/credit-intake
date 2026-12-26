"""Prefetch a public form with an independent HTTP client on a transport failure."""
from hashlib import sha256
from pathlib import Path
from urllib.error import URLError
from stage46.corpus import fetch

def ensure(folder,key,ref):
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/key
    limit=25000000
    try:
        fetch(path,ref['url'],limit,ref['sha256'])
    except (URLError,TimeoutError):
        import requests
        with requests.get(ref['url'],stream=True,timeout=60) as response:
            response.raise_for_status()
            data=response.raw.read(limit,decode_content=True)
        if len(data)>=limit or sha256(data).hexdigest()!=ref['sha256']:
            raise ValueError('source changed: '+key)
        with path.open('xb') as stream:
            stream.write(data)

def prepare(root,spec):
    for key,ref in spec['sources'].items():
        ensure(root,key,ref)
        print(key,'OK',flush=True)

if __name__=='__main__':
    import sys
    from .plan import spec
    prepare(Path(sys.argv[1])/'82',spec())
