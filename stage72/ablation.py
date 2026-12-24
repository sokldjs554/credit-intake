"""Skew diagnostic after freeze. Same crop method on raw pixels and deskewed pixels."""
from pathlib import Path
import sys,json
from .reader import fitz,np,band,read_title
from .policy import number
from stage59.data import packet
from stage67.bench import variant
from .plan import jobs,R
from audit71 import rows,table

def measure(root,group,path):
    lookup={(x['group'],x['packet']):x for x in rows(path)}
    for v,i,s,g in jobs():
        if v!=group:
            continue
        original=packet(s,g,root/'72')
        pdf=variant(original,v)
        with fitz.open(stream=pdf,filetype='pdf') as doc:
            data=lookup[v,i]['evidence']
            native=lookup['original',i]['evidence']
            for j,(page,e,ref) in enumerate(zip(doc,data,native,strict=True),1):
                z=min(960/page.rect.width,1600/page.rect.height)
                pix=page.get_pixmap(matrix=fitz.Matrix(z,z),colorspace=fitz.csGRAY)
                x=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
                raw=number(read_title(band(x),6))
                yield dict(packet=i,page=j,reference=ref['base_number'],baseline=e['base_number'],
                           crop=raw,aligned=e['band_number'],angle=e['angle'],applied=e['aligned'])

if __name__=='__main__':
    print(table(list(measure(Path(sys.argv[1]),'skew',Path(sys.argv[2]) if len(sys.argv)>2 else R/'output.jsonl'))),end='')
