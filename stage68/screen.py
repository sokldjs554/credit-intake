"""Run the historical overlap check independently."""
from stage66b.screen import finish,run,verify,verify_plan,previous,old,spec,current,new,follow
from stage67.plan import spec as test
from .plan import spec as final
from pathlib import Path
import sys

if __name__=='__main__':
    *past,a,b,c,d,e,f,g,h,i,j,k,l,m=map(Path,sys.argv[1:])
    history=finish(verify(run(*past),a),b,c,d,e)
    for plan,folder,expected in [(previous,f,1734),(old,g,1803),(spec,h,1875),
                                  (current,i,1963),(new,j,2074),(follow,k,2215),(test,l,2349),(final,m,2600)]:
        history=verify_plan(history,plan(),folder,expected)
