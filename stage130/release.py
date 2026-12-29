"""Reproduction delta. Keep PDFs and third-party model weights out."""
from pathlib import Path
import json,sys,zipfile
from stage130.package import ROOT,HERE,standalone

def pack(dist):
    with zipfile.ZipFile(dist/'ai/credit-check.zip','w',zipfile.ZIP_DEFLATED) as z:
        for folder in ('stage130','records/130'):
            for file in (ROOT/folder).glob('*'):
                if file.is_file(): z.write(file,str(file.relative_to(ROOT)))
        for path in ['stage119/model.py','records/119/pair.pt','webapp/workspace.js','webapp/models.js','webapp/reader.js',
                     'webapp/review.html','webapp/reader.css','webapp/understand.js','tools/check_browser_reader.py']:
            z.write(ROOT/path,path)
        z.writestr('README.md',(HERE/'REPLAY.md').read_text())
        for path in ['adapter.pt','probe.pt']:
            z.write(ROOT/'records/120'/path,'records/120/'+path)
        for source in ['stage115/vision.py','stage120/cache_vlm.py','stage120/lora.py','stage120/vlm.py','stage121/vlm.py']:
            # Full original modules are in the research branch. Only include their exact runtime pieces here.
            from stage130.package import select
            names={'vision':['render'],'cache_vlm':['PROMPT'],'lora':['Adapter'],'vlm':['decide','THRESHOLD','resolve']}
            header='import re\nfrom math import isfinite\nfrom torch import nn\n'
            if source.startswith('stage121/'):header+='from stage120.vlm import decide\n'
            z.writestr(source,header+select(source,names[Path(source).stem])+'\n')

if __name__=='__main__':pack(Path(sys.argv[1]))
