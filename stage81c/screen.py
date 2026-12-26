"""Run the historical overlap check independently."""
from stage66b.screen import finish,run,verify,verify_plan,previous,old,spec,current,new,follow
from stage67.plan import spec as test
from stage68.plan import spec as final
from stage68b.plan import spec as confirm
from stage69.plan import spec as final69
from stage70.plan import spec as final70
from stage71.plan import spec as final71
from stage71b.plan import spec as confirm71
from stage71c.plan import spec as new71
from stage72.plan import spec as new72
from stage72b.plan import spec as confirm72
from stage73.plan import spec as test73
from stage74.plan import spec as test74
from stage75.plan import spec as test75
from stage76.plan import spec as test76
from stage77.plan import spec as test77
from stage78.plan import spec as test78
from stage79.plan import spec as test79
from stage79b.plan import spec as test79b
from stage80.plan import spec as test80
from stage80b.plan import spec as test80b
from stage81.plan import spec as test81
from stage81b.plan import spec as test81b
from .plan import spec as test81c
from pathlib import Path
import sys

if __name__=='__main__':
    *past,a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,t,u,w,x,y,z,last,current77,current78,current79,current79b,current80,current80b,current81,current81b,current81c=map(Path,sys.argv[1:])
    history=finish(verify(run(*past),a),b,c,d,e)
    for plan,folder,expected in [(previous,f,1734),(old,g,1803),(spec,h,1875),
                                  (current,i,1963),(new,j,2074),(follow,k,2215),(test,l,2349),(final,m,2600),(confirm,n,2895),(final69,o,3053),(final70,p,3179),(final71,q,3364),(confirm71,r,3525),(new71,t,3631),(new72,u,3742),(confirm72,w,3811),(test73,x,3832),(test74,y,3905),(test75,z,3947),(test76,last,4014),(test77,current77,4088),(test78,current78,4168),(test79,current79,4213),(test79b,current79b,4298),(test80,current80,4343),(test80b,current80b,4389),(test81,current81,4429),(test81b,current81b,4484),(test81c,current81c,4545)]:
        history=verify_plan(history,plan(),folder,expected)
