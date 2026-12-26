"""Use saved proposals without any labels to produce a capacity-limited local queue."""
import argparse,json
from pathlib import Path
from stage81.queue import protected

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['81','81b','81c'])
    p.add_argument('condition',choices=['original','reordered','jpeg','low','skew'])
    p.add_argument('--input',type=Path)
    a=p.parse_args()
    path=a.input or Path(__file__).resolve().parents[1]/'records'/a.stage/'output.jsonl'
    with path.open() as f:
        print(json.dumps(protected([r for r in map(json.loads,f) if r['group']==a.condition]),indent=2))
