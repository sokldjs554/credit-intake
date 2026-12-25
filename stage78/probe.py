"""Post-hoc two-crop diagnosis, separate from the frozen inference path."""
from pathlib import Path
import csv,sys,re
from stage59.data import packet
from stage67.bench import variant
from stage72.reader import fitz,read_title,band
from stage77.context import aligned
from .plan import R,jobs


def probe(root):
    with (R/'outside.csv').open(encoding='utf8') as f:
        errors=list(csv.DictReader(f))
    for v,i,s,g in jobs():
        subset=[a for a in errors if a['group']==v and int(a['packet'])==i]
        if not subset:
            continue
        raw=variant(packet(s,g,root/'78'),v)
        spans=[k for k in g for _ in range(s['docs'][k]['pages'])]
        with fitz.open(stream=raw,filetype='pdf') as doc:
            for a in subset:
                j=int(a['right'])
                x=aligned(doc[j-1])
                target=s['docs'][spans[j-1]]['title']
                hits=[target in re.sub('[^가-힣]','',read_title(crop,mode)[:70])
                      for crop,mode in [(band(x),6),(x[:230,35:-35],11)]]
                yield [v,i,j,target,a['title'],a['risk'],a['baseline_rank'],a['new_rank'],*hits]


if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow('group packet right target title_score risk_score old_rank new_rank line_match block_match'.split())
    writer.writerows(probe(Path(sys.argv[1])))
