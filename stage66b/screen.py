"""Replay historical similarity filters with original PDFs, in chronological order."""
from pathlib import Path
import sys
from stage64.screen import finish, run, verify, verify_plan, previous, old, spec
from stage65.plan import spec as current
from stage66.plan import spec as new
from .plan import spec as follow

if __name__=='__main__':
    *past,a,b,c,d,e,f,g,h,i,j,k=map(Path,sys.argv[1:])
    history=finish(verify(run(*past),a),b,c,d,e)
    history=verify_plan(history,previous(),f,1734)
    history=verify_plan(history,old(),g,1803)
    history=verify_plan(history,spec(),h,1875)
    history=verify_plan(history,current(),i,1963)
    history=verify_plan(history,new(),j,2074)
    verify_plan(history,follow(),k,2215)
