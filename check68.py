"""Standard library only. Run from an extracted copy without installing anything."""
import json,csv,io
from hashlib import sha256
from pathlib import Path
import audit68
import audit68b

FOLDER=Path(__file__).resolve().parent/'records'


def verify():
    for path,expected in json.loads((FOLDER/'68b/digests.json').read_bytes()).items():
        if sha256((FOLDER/path).read_bytes()).hexdigest()!=expected:
            raise ValueError('record changed: '+path)
    results={}
    for tag,audit in [('68',audit68),('68b',audit68b)]:
        report=audit.build()
        for key,text in report.items():
            if text.encode()!=(FOLDER/tag/key).read_bytes():
                raise ValueError('changed table: '+tag+'/'+key)
        values=json.loads(report['summary.json'])
        if values['automatic_registration']:
            raise ValueError('registration prohibited')
        stats=list(csv.DictReader(io.StringIO(report['comparison.csv'])))
        for r in stats:
            if r['method']!='candidate':
                continue
            v=r['group']
            if (int(r['passed'])+int(r['review'])!=int(r['edges']) or
                int(r['missed'])+int(r['extra'])!=int(r['unmarked']) or
                int(r['lost_unmarked'])!=0):
                raise ValueError('accounting failure '+v)
        results[tag]=(values,stats)
    return results


if __name__=='__main__':
    for tag,(summary,stats) in verify().items():
        print(tag,'검산 일치 · 교체 기준 통과',summary['eligible'],'· 자동 등록',summary['automatic_registration'])
        for r in stats:
            if r['method'] in ('prior','candidate') and r['group']!='repeat':
                print(r['group'],r['method'],'미표시',r['unmarked'],'정답→오답',r['lost'],
                      '오답→정답',r['fixed'],'검수',r['review'],'복원',r['exact_docs'])
