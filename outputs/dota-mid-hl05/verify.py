"""Local compilation sanity checks for all parts of a prospective matchup."""
import sys
from arena import *
from integrate import patch
from dragon import scripts
from engine import ROOT
from roster import settings
from lupa.lua51 import LuaRuntime
def check(actors):
    members=list(actors)
    vm=LuaRuntime()
    config=(C/'config00.lua').read_text()+'\n'+settings()
    for i,n in enumerate(members):
        a,b=n,members[(i+1)%len(members)]
        ha,hb=BOTS[i%5],'dragon_knight'
        header,program=compose(side(ha,a),side(hb,b),actors,{k:configuration(k) for k in [actors[a]['source'],actors[b]['source']]})
        base=patch((C/'lane/player.lua').read_text(),program)
        lab,shop=scripts(config,header,base,(C/'lane/lab.lua').read_text())
        for src in [config+header+'\nlocal HOME_MODEL,AWAY_MODEL={},{}\n'+base,(HERE/'observer.lua').read_text()+lab,shop]:
            vm.compile(src)
    print('Lua 5.1 OK:',len(members),'pairs, player, observer+DK, purchase')
if __name__=='__main__':
    check({a:scheme(a) for a in sys.argv[1:]})
