"""Rescore fresh predictions in an isolated directory without copying labels."""
import argparse
from pathlib import Path
import json
import audit_transfer as audit

def main(directory):
    local={'45/vlm.jsonl':'vlm.jsonl','45/evidence.jsonl':'evidence.jsonl',
           '46/results.jsonl':'results.jsonl','47/results.jsonl':'manuals.jsonl','47/extra.jsonl':'extra.jsonl'}
    def reader(rel):
        return [json.loads(line) for line in (directory/local[rel]).read_text(encoding='utf8').splitlines()]
    old=audit.rows
    try:
        audit.rows=reader
        for fn in (audit.vlm,audit.evidence,audit.boundary,audit.manuals,audit.followup):
            print(fn.__name__,json.dumps(fn(),ensure_ascii=False))
    finally:
        audit.rows=old

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    main(p.parse_args().directory)
