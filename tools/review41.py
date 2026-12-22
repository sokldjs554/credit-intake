"""Local integration probe on synthetic PDFs. No external recipient."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
from webapp import server as w


def run(cache, lang, samples, model):
    w.SAMPLES=samples
    w.warmup(cache,lang,model,not model)
    if w.PL is None:
        raise RuntimeError('model initialization')
    report={}
    with TemporaryDirectory() as tmp:
        w.LEDGER=Path(tmp)
        for key in ('H07','H02','H06','N05'):
            record=w.analyze(w.sample(key))
            r=record['result']
            status=Counter(row['crosscheck']['status'] for d in r['docs'] for row in d['rows']
                           if 'crosscheck' in row)
            info=dict(pages=len(record['pages']),docs=len(r['docs']),initial=r['adapted']['state'],
                      evidence=status,ms=record['ms'],registration_rows=0)
            if key=='H02':
                w.validate_quarantine(r,4,'different company')
            info['after']=r['adapted']['state']
            if info['after']=='ready':
                if key not in ('H02','H07') or not status['agree']:
                    raise RuntimeError('unexpected release')
                # Simulate an explicit human action on a test-only local receiver.
                info['registration_rows']=w.register(record)['rows']
                if info['registration_rows']!=1 or w.register(record)['rows']!=1:
                    raise RuntimeError('duplicate')
            else:
                try:
                    w.register(record)
                except ValueError:
                    pass
                else:
                    raise RuntimeError('review bypass')
            report[key]=info
    return dict(model=w.NUMBER_READER[1],cases=report)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('cache','lang','samples'):
        p.add_argument(name,type=Path)
    p.add_argument('--ocr40',type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.cache,args.lang,args.samples,args.ocr40),ensure_ascii=False,indent=2))
