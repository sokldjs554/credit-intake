"""A local, review-only single-page inference command. No answer key or network."""
import argparse
import json
from pathlib import Path

import torch
from serving.financial import extract, load, patches


def inspect_file(pdf, page, weights):
    gray = patches(pdf.read_bytes(),page)
    result = dict(page=page,unit='십억원',eligible_for_registration=False)
    for phase in ('base','tuned'):
        data = extract(gray,load(weights,'layout',phase),load(weights,'kie',phase))
        for item in [*data['rows'],*data['fields'].values()]:
            if 'box' in item:
                item['pdf_points']=[round(n/2.8+(60 if i%2 else 0),2)
                                    for i,n in enumerate(item['box'])]
        result[phase]=data
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('page',type=int,help='one-based page of consolidated income statement')
    parser.add_argument('--weights',type=Path,default=Path(__file__).resolve().parents[1]/'records/23/models')
    args=parser.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(inspect_file(args.pdf,args.page,args.weights),ensure_ascii=False,indent=2))
