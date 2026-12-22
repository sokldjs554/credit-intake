"""Assemble a private Windows kit without financial images or trained private weights."""
import ast, hashlib, json, shutil, sys
from pathlib import Path

out,cache,lang,samples,eng=map(Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)


def add(src,rel=None):
    dest=out/(rel or src)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():dest.unlink()
    shutil.copyfile(src,dest)


def subset(name,prefix,names):
    raw=Path(name).read_text(encoding='utf-8')
    nodes={item.name:ast.get_source_segment(raw,item) for item in ast.parse(raw).body
           if isinstance(item,(ast.FunctionDef,ast.ClassDef))}
    dest=out/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text('# Exact source functions from '+name+'\n'+prefix+'\n\n'+'\n\n'.join(nodes[n] for n in names)+'\n',
                    encoding='utf-8')


for p in ('stage42','webapp','tools','models','data','extract','rules','serving'):
    (out/p).mkdir(exist_ok=True)
    (out/p/'__init__.py').touch()
for src in ('data/page_dataset','models/footer','models/document','models/recovery','models/title_review',
            'extract/amount_review','extract/application_amount','extract/company_pair','rules/registration',
            'rules/packet_review','rules/intake_dates','serving/registration_http','serving/dispatch',
            'serving/crosscheck','serving/digits41','experiments/margins','local41/check'):
    add(src+'.py')
for src in ['stage42/*.py','experiments/credit40/*.py','experiments/credit40/practice/*.py',
            'experiments/credit40/evidence/user-windows/comparison-40-*.json']:
    for f in Path('.').glob(src):add(f)
for item in ['strip.pt','print37.pt','pretrain40.json']:
    add('experiments/credit40/'+item)
add('records/42/protocol.md')
add('/usr/share/common-licenses/Apache-2.0','LICENSE-APACHE.txt')
subset('serving/split_pdf.py','import math\nfrom models.footer import parse_footer',['review_ranges'])
subset('serving/numeric_review.py','import re',['accept'])
source=Path('serving/intake.py').read_text(encoding='utf-8')
subset('serving/intake.py',"""from hashlib import sha256
from extract import application_amount as won, company_pair as company, amount_review
from rules import intake_dates as dates, packet_review as review
"""+source[source.index('LABELS ='):source.index('def _read')],['inspect_fields','validate','payload'])
subset('webapp/server.py','from datetime import datetime\nfrom hashlib import sha256',['validate_quarantine','register'])
subset('tools/check_registration.py','import json',['wire'])
subset('tools/registration_trial.py',"""from pathlib import Path
import sys,subprocess,sqlite3
from contextlib import closing
from tools.check_registration import wire
from serving.dispatch import request
ROOT=Path(__file__).resolve().parents[1]""",['Receiver'])
add(cache/'packet11-int8.onnx','pdf42/packet11-int8.onnx')
add(lang/'kor.traineddata','pdf42/kor.traineddata')
add(eng/'eng.traineddata','pdf42/eng.traineddata')
add('records/21/heads.json','pdf42/heads.json')
cases={}
for folder in (Path('records/21'),Path('records/21/number')):
    for case in json.loads((folder/'manifest.json').read_bytes())['cases']:
        k=case['key']
        if k in ('H07','H02','H06','N05'):
            cases[k]=case
            add(samples/k/'input.pdf','pdf42/'+k+'.pdf')
(out/'pdf42/cases.json').write_text(json.dumps(cases,ensure_ascii=True))
for src in Path("records/42").glob("*.json"):add(src)
add("tools/synthetic42.py")
for name in ('START-42.cmd','PDF-ONLY.cmd','README.txt','NOTICE.txt','pdf-deps.txt'):
    f=Path('stage42')/name
    if f.exists():
        raw=f.read_text(encoding='utf-8').replace('\r\n','\n').replace('\n','\r\n')
        (out/name).write_bytes(raw.encode('utf-8' if name.endswith('.cmd') else 'utf-8-sig'))
files=sorted(f for f in out.rglob('*') if f.is_file() and f.name!='SHA256SUMS')
(out/'SHA256SUMS').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(out).as_posix()+'\n'
                                    for f in files),encoding='utf-8')
