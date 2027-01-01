"""Revise the decision program using data about the competition for the next attack."""
from pathlib import Path
from supplies import stocks
here=Path(__file__).resolve().parents[1]
def generate(table='timing1',name='v2'):
    s=(here/'policies/v1.lua').read_text()
    def edit(x,y):
        nonlocal s
        assert s.count(x)==1,x
        s=s.replace(x,y)
    def block(x,y,b):
        edit(s[s.index(x):s.index(y,s.index(x)+1)],b)
    edit('local memo,serial', (here/'policies'/(table+'.lua')).read_text()+'\nlocal memo,serial')
    edit('local before,loss,after,soonest,attackers,air=0,0,0,9,0,0', 'local before,loss,after,soonest,attackers,air,more,airLate=0,0,0,9,0,0,0,0')
    edit('if dt<=eta+4/30 then after=after+dmg end','if dt<=eta+4/30 then after=after+dmg end\n                if dt<=eta+8/30 then more=more+dmg end')
    edit('if dt<=eta then air=air+x end','if dt<=eta then air=air+x end\n                if dt<=eta+4/30 then airLate=airLate+x end')
    edit('return loss,before,after,soonest,attackers,air','return loss,before,after,soonest,attackers,air,more,airLate')
    edit('local predicted,pre,post,first,n,air=forecast', 'local predicted,pre,post,first,n,air,more,airLate=forecast')
    edit('local soon,stand,focus=1e4,nil,nil','local soon,stand,focus=1e4,nil,nil\n    local reserve,slotScore,option=nil,-9,nil')
    edit('ranged and max(285,range-(cfg.close or 172))','ranged and max(285,range-(cfg.close or 125))')
    edit('            if untilHit<soon and d<1170 and not (m.attempt and t-m.attempt<.78) then','''            if untilHit<soon and d<1170 and not (m.attempt and t-m.attempt<.78) and (z>-.62 or not focus) then''')
    block('        local threshold=(k==5','    end\n    for _,u in ipairs(enemy)', '''        if h>dmg+148 or z>1.85 then return end
        local gone,hit0,early=timing(features(h,dmg,eta,pre,predicted,post,slope,air,first,n,risk,extra,ranged,k,p.z-loc.z,d))
        local gone1,hit1,early1=timing(features(h,dmg,eta+4/30,predicted,post,more,slope,airLate,first,n,risk,extra,ranged,k,p.z-loc.z,d))
        -- A last hit consumes the next attack cycle. Waiting is scored on the same unit
        -- one decision into the future. Reconsider the full action set on every step.
        local cost=extra/680
        local urgency=(cfg.pressure or .20)*risk
        local take=hit0-(cfg.miss or .31)*early-.045*gone-cost
        local wait=hit1-.31*early1-.09*gone1-(cfg.patience or .065)-urgency-cost
        local fire=h<=dmg*.96 and extra<85
        local threshold=(k==5 and (cfg.early or .35) or (cfg.earlyDn or .34))+urgency
        local likely=early<=threshold or (z<=.89 and early<.52)
        if k==5 and not fire and (not likely or wait>take) and hit1>slotScore and hit1>.37 then
            slotScore=hit1;reserve=u
        end
        if not fire and (not likely or wait>take or z<-.46 or z>1.42) then return end
        if k==6 and soon<(cfg.reserve or .93) then return end
        local rank=(k==5 and (cfg.priority or 1.25) or 0)+take+.20*risk
        if k==5 and u:GetAttackRange()>320 then rank=rank+.13 end
        if rank>score then
            score=rank;best=u;kind=k
            option={m.uid,z,gone,hit0,early,hit1,take,wait}
        end
''')
    edit('    if best then return hit(best,kind) end','''    if best then
        if option then print(fmt('V5_PICK %d %d %d %d %.3f %.3f %.3f %.3f %.3f %.3f %.3f',id,step,kind,unpack(option))) end
        return hit(best,kind)
    end
    if reserve and slotScore>(cfg.keep or .58) and hp>.38 then
        print(fmt('V5_WAIT %d %d %d %.3f',id,step,stampUnit(reserve).uid,slotScore))
        return
    end''')
    # Support Lua 5.1 in offline checks and the game Lua runtime.
    edit('unpack(option)','option[1],option[2],option[3],option[4],option[5],option[6],option[7],option[8]')
    s=stocks(s)
    (here/'policies'/(name+'.lua')).write_text(s)
if __name__=='__main__':generate()
