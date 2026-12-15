"""Inspect one local PDF without importing the evaluation key or sending it anywhere."""
import argparse
import json
from pathlib import Path

import pymupdf as pdf

from serving.domestic import FIELDS, PERIOD, form_headers, spans, statement


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='task', required=True)
    forms = sub.add_parser('forms')
    forms.add_argument('file', type=Path)
    table = sub.add_parser('statement')
    table.add_argument('file', type=Path)
    table.add_argument('page', type=int)
    table.add_argument('scope', choices=FIELDS)
    table.add_argument('period')
    args = parser.parse_args()
    with pdf.open(args.file) as doc:
        if not doc.is_pdf or doc.needs_pass:
            parser.error('expected an unencrypted PDF')
        if args.task == 'forms':
            if not 1 <= len(doc) <= 20:
                parser.error('supported packet size is 1 to 20 pages')
            result = form_headers(doc)
            for key in ('ocr', 'native', 'fused'):
                result[key+'_spans'] = spans(result[key])
        else:
            if not 1 <= args.page <= len(doc) or not PERIOD.fullmatch(args.period):
                parser.error('check page and period (e.g. 1Q24)')
            result = statement(doc[args.page-1], args.scope, args.period)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
