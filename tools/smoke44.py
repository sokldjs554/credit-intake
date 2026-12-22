"""Run the packaged evaluator with an explicitly synthetic ONNX model and kit."""
from pathlib import Path
import json
import sys

repo=Path(__file__).resolve().parents[1]
kit, output = map(lambda x: Path(x).resolve(), sys.argv[1:])
sys.path.insert(0,str(kit/'credit44'))
import run44

r=run44.execute(kit/'credit42',repo/'models/synthetic-digits.onnx',surrogate=True)
run44.save(output,r,kit/'credit42')
if (not r['surrogate'] or not r['regression_pass'] or r['summary']['baseline']['passed']!=4
    or not all(x['controls']['common_error_undetected'] for x in r['rows'] if x['key']=='H07')):
    raise SystemExit('synthetic checks failed')
print(json.dumps(r['summary'],indent=2))
