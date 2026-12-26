from pathlib import Path
import sys
from stage105.run import collect
from stage115.run import predict
from stage116.evaluate import visual
from . import plan


def run(folder,root,dest):
    dest.mkdir(parents=True,exist_ok=True)
    collect(plan,root,folder,dest/'trace.jsonl')
    predict(dest/'trace.jsonl',dest/'inference.jsonl',True)
    visual(plan,folder,dest/'visual.jsonl')


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
