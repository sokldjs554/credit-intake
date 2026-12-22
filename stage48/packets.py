import hashlib
import json
from pathlib import Path

import fitz

ROOT=Path(__file__).resolve().parents[1]
def sha(data):
    return hashlib.sha256(data).hexdigest()

def plan(extra=False):
    if extra:
        raw=(ROOT/"records/49/extra.json").read_bytes()
        if sha(raw)!="2ff04f0c47b710ad0aa6c248fa80620f29cd14a1c4a05aa31d2c069560fd8009":
            raise ValueError("extra manifest changed")
        return json.loads(raw)
    raw=(ROOT/'records/48/plan.json').read_bytes()
    if sha(raw)!='4ee0088a8ca2c690b3426f584ff9525956ff8ec681e437340e701324cebba14a':
        raise ValueError('manifest changed')
    return json.loads(raw)

def packets(cache,extra=False):
    cache.mkdir(exist_ok=True,parents=True)
    spec=plan(extra)
    for i,group in enumerate(spec['packets'],1):
        with fitz.open() as merged:
            for k in group:
                meta=spec['documents'][k]
                url=meta['url']
                local=cache/url.split('gov/')[-1].replace('/','-')
                if not local.exists():
                    import requests
                    resp=requests.get(url,timeout=45)
                    resp.raise_for_status()
                    if sha(resp.content)!=meta['sha256']:
                        raise ValueError('source changed')
                    local.write_bytes(resp.content)
                data=local.read_bytes()
                if sha(data)!=meta['sha256']:
                    raise ValueError('PDF checksum')
                with fitz.open(stream=data,filetype='pdf') as doc:
                    merged.insert_pdf(doc)
            yield i, merged.tobytes(no_new_id=True)
