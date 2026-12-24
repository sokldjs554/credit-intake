"""Post-evaluation failure isolation. Report only IDs, never modify predictions."""
import csv,sys
from pathlib import Path
from stage59.data import packet
from stage67.bench import variant
from stage72.reader import fitz,np,rotate,slope,band,read_title
from stage75.region import crop
from stage75.label import parse
from .plan import R,jobs
from .reader import Reader


def probe(root,writer):
    with (R/'outside.csv').open(encoding='utf8') as source:
        errors=list(csv.DictReader(source))
    with Reader() as reader:
        for v,i,s,g in jobs():
            relevant=[a for a in errors if a['group']==v and int(a['packet'])==i]
            if not relevant:
                continue
            raw=variant(packet(s,g,root/'76'),v)
            with fitz.open(stream=raw,filetype='pdf')as doc:
                for a in relevant:
                    j=int(a['right'])
                    page=doc[j-1]
                    scale=min(960/page.rect.width,1600/page.rect.height)
                    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
                    x=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
                    angle=slope(x)[0] if v in ('jpeg','low','skew') else 0
                    if .35<=abs(angle)<=5:
                        x=rotate(x,angle)
                    kind,box,region=crop(x)
                    code=reader.code(region) if region is not None else ''
                    writer.writerow([v,i,j,a['new_flag'],a['y'],kind,code,parse(read_title(band(x),6)),
                                     parse(read_title(x[:240,35:-35],11))])


if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow('group packet page marked target_split kind forced_roi forced_line forced_block'.split())
    probe(Path(sys.argv[1]),w)
