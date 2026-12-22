"""One local packet, no answer sheet, network or registration."""
import argparse
import json
from pathlib import Path

from .controls import safe_review

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--mode',choices=['ocr','retry','select','all'],default='ocr')
    p.add_argument('--model',type=Path)
    args=p.parse_args()
    model=None
    if args.mode in ('select','all'):
        if not args.model:
            p.error('supply --model for vision modes')
        from .trial import Vision
        model=Vision(args.model)
    if args.input.stat().st_size>8_000_000:
        p.error('PDF size limit')
    result=safe_review(args.input.read_bytes(),args.mode,model)
    with args.output.open('x',encoding='utf8') as out:
        json.dump(result,out,indent=2)
    print(len(result['documents']),'segments; review only')

if __name__=='__main__':
    main()
