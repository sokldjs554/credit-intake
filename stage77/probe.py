"""Post-hoc diagnosis of queue misses. Never consulted by the predictor."""
import csv,sys
from pathlib import Path
from stage59.data import packet
from stage67.bench import variant
from stage72.reader import fitz,read_title,band
from .plan import R,jobs
from .context import aligned
from .policy import heading


def probe(root):
    with (R/'outside.csv').open(encoding='utf8') as source:
        errors=list(csv.DictReader(source))
    for v,i,s,g in jobs():
        relevant=[a for a in errors if a['group']==v and int(a['packet'])==i]
        if not relevant:
            continue
        raw=variant(packet(s,g,root/'77'),v)
        with fitz.open(stream=raw,filetype='pdf') as doc:
            for a in relevant:
                j=int(a['right'])
                x=aligned(doc[j-1])
                line=heading(read_title(band(x),6))
                block=heading(read_title(x[:230,35:-35],11))
                yield [v,i,j,a['new_rank'],a['flags'],a['trigger'],line['code'],line['standalone'],
                       block['code'],block['standalone']]


if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow('group packet right rank flags trigger line_id line_title block_id block_title'.split())
    writer.writerows(probe(Path(sys.argv[1])))
