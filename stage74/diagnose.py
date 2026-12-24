"""Post-evaluation evidence probe. Never feeds the queue or detector."""
import csv,sys
from pathlib import Path
import fitz
from stage59.data import packet
from stage67.bench import variant
from stage72.reader import scan
from stage72.policy import number
from audit74 import R,rows,table,jobs

def probe(root):
    def read(name):
        with (R/name).open(encoding='utf8') as f:
            return list(csv.DictReader(f))
    def key(e):
        return e['group'],int(e['packet']),int(e['right'])
    errors={key(e):e for e in read('boundaries.csv') if e['group']!='repeat' and e['y']!=e['new']}
    ranks={key(e):int(e['rank']) for e in read('queue.csv')}
    data={(r['group'],r['packet']):r for r in rows(R/'output.jsonl')}
    out=[]
    for v,i,s,g in jobs():
        for group,idx,j in errors:
            if (v,i)!=(group,idx):
                continue
            r=data[v,i]
            q=r['evidence'][j-1]
            a=errors[v,i,j]
            pdf=variant(packet(s,g,root/'74'),v)
            with fitz.open(stream=pdf,filetype='pdf') as src,fitz.open() as one:
                one.insert_pdf(src,from_page=j-1,to_page=j-1)
                angle,method,aligned,line,block=scan(one.tobytes())[0]
            out.append(dict(group=v,packet=i,right=j,rank=ranks.get((v,i,j)),inside=a['new_p20'],
                      expected=a['y'],proposed=a['new'],route=r['routes'][j-1],calls=r['calls'][j-1],
                      selected_number=q['number'],conflict=q['conflict'],probe_line=number(line),
                      probe_block=number(block),aligned=aligned,angle=angle))
    return table(out)
if __name__=='__main__':
    print(probe(Path(sys.argv[1])),end='')
