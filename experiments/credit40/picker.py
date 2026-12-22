"""Windows file chooser with a console fallback. Never echo selected filenames."""
import os, sys
from pathlib import Path
import credit33 as c

def choose(ds):
    fields=[]
    for i,(name,key,_) in enumerate(c.SPECS[ds]):
        title=f"{ds} · {'원천' if i==0 else '라벨'} · {name} ({key})"
        print(title,flush=True)
        try:
            import tkinter as tk
            from tkinter.filedialog import askopenfilename
            app=tk.Tk()
            try:
                app.withdraw()
                app.attributes('-topmost',True)
                answer=askopenfilename(parent=app,title=title,initialdir=str(fields[0].parent) if fields else str(Path.home()/'Downloads'),
                    filetypes=[('ZIP','*.zip'),('All','*.*')])
            finally:
                app.destroy()
        except (ImportError,RuntimeError):
            answer=manual()
        except Exception as e:
            if type(e).__name__!='TclError':raise
            answer=manual()
        c.require(answer,'선택 취소')
        fields.append(Path(answer))
    return c.find_pair(Path.home()/'Downloads',ds,*fields)

def manual():
    value=input('ZIP 경로를 입력하거나 끌어 놓은 뒤 Enter > ').strip()
    if value.startswith('& '):value=value[2:].strip()
    return value.strip('"').strip("'")
