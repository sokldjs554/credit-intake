"""One deskewed title reread on unresolved scanned joins, accepting exact classes only."""
from stage80.reader import fitz,np,slope,rotate,band,title
from .policy import heading

def recover(pdf,pool,r):
    heads=r['first_title']
    names={e['title'] for e in r['list81']}
    missing=names-set(heads)
    indices=[j for j,e in enumerate(r['prior81'],1)
             if not heads[j] and not e['split'] and r['relation'][j-1]=='none']
    results={}
    if not (indices and missing and r['ocr'] and len(names)>=2):
        return results
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for j in indices:
            p=doc[j]
            scale=min(800/p.rect.width,1600/p.rect.height)
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
            x=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
            a,_=slope(x)
            crop=band(rotate(x,a) if .35<=abs(a)<=5 else x)
            name=heading(title(pool.readers[0],crop,6))
            results[str(j+1)]=dict(angle=a,title=name if name in missing else '')
    return results
