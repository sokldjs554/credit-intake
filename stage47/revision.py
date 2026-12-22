"""Follow-up on independent PDFs. Read only page text and coordinates, in order."""
from pathlib import Path
import argparse
import json
import re
import fitz

from stage47.headers import combine,evidence

def revised(signals):
    last=None
    pending=False
    out=[]
    for usable,heading in signals:
        if not usable:
            # Do not silently join an unreadable page.
            return None
        if not heading or re.match(r'^제[0-9]+조',heading):
            out.append(0)
            continue
        match=re.fullmatch(r'(.{3,}(?:설명서|약관|계약서))(요약|전체|전문|상세)',heading)
        if match:
            name,part=match.groups()
            same=part!='요약' and pending and last==name
            pending=part=='요약'
            last=name
            out.append(int(not same))
        else:
            last=heading
            pending=False
            out.append(1)
    return out[1:]

def run(folder,out):
    from stage46.corpus import fetch,manifest
    folder.mkdir(parents=True,exist_ok=True)
    with out.open('x') as stream:
        for i,g in enumerate(manifest('47/extra.json'),1):
            with fitz.open() as merged:
                truth=[]
                for d in g:
                    data=fetch(folder/d['digest'],d['url'],800000,d['digest'])
                    with fitz.open(stream=data,filetype='pdf') as doc:
                        if len(doc)!=d['pages']:
                            raise ValueError('page count')
                        merged.insert_pdf(doc)
                        truth.extend(int(j==0) for j in range(len(doc)))
                signals=[evidence(p) for p in merged]
                before=combine(signals,[0]*(len(signals)-1))[0] if all(x[0] for x in signals) else None
                after=revised(signals)
                print(json.dumps(dict(packet=i,kind=g[0]['kind'],truth=truth[1:],
                    before=before,after=after,registration=False)),file=stream,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    run(args.folder,args.output)
