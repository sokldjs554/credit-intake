import json
from pathlib import Path
import sys
from .trial import Vision
from .packets import packets
from .pipeline import intake

def run(cache,output,model):
    engine=Vision(model)
    with output.open('x') as out:
        for i,data in packets(cache,True):
            for mode in ['ocr','standard','retry','select','all']:
                row=intake(data,'ocr' if mode=='standard' else mode,engine,scale=2 if mode=='standard' else 1)
                print(json.dumps(dict(packet=i,mode=mode,masked=False,**row)),file=out,flush=True)
                print(i,mode,row['ms'],flush=True)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
