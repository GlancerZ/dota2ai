"""HL07 runs exclusively in disposable private lab clones and builds on the frozen HL06 policy."""
from pathlib import Path
import sys, os, math, json, time, queue, gzip, copy
HERE=Path(__file__).resolve().parent
SIX=HERE.parent/'dota-mid-hl06'
sys.path.insert(0,str(SIX))
import hybrid as hl
import arena6 as lib
import audit6 as audit
from arena6 import BOTS,score,sha,dumps,sub,lua,freeze,LuaRuntime,fixture,ThreadPoolExecutor
TEMP=lib.ROOT/'work/scratch/hl7-dev'
lib.TEMP=hl.TEMP=TEMP
store=HERE/'results'
models=HERE/'models'
models.mkdir(exist_ok=True)
def read(name):return (HERE/name).read_text()
def policy(weights):
    src=hl.policy()
    assert sha(src.encode())==(SIX/'policy.sha256').read_text().strip()
    mod=sub(read('options.lua'),'__ACTOR__',lua(weights))
    src=sub(src,'local function findWard(bot,loc)',mod+'\nlocal function findWard(bot,loc)')
    src=sub(src,'walk,hit,inventory,spend)\n    local risk','walk,hit,inventory,spend,cd,enemy,own,threat)\n    local risk')
    src=sub(src,'walk,hit,inventory,spend)\n        if mk','walk,hit,inventory,spend,cd,enemy,own,threatened)\n        if mk')
    src=sub(src,'    local function log(k,a,b)',"""    local function choose(head,d,phase,extra)
        return agent(head,bot,id,step,cfg,foe,fd,hp,soon,best,range,cd,enemy,own,threat,loc,d,phase,extra)
    end
    local function log(k,a,b)""")
    # Do not cancel an imminent last hit with ward orders. The agent chooses between waves as well.
    src=sub(src,'                plan.commit=t+min',"""                if cfg.options and not choose(5,d/1000,min(1,t/90),bit(valuable)) then
                    plan.nextHit=t+1.9
                else
                plan.commit=t+min""")
    src=sub(src,'                return hit(ward,8)','                return hit(ward,8)\n                end')
    src=sub(src,"                local scan=fd<1250", """                local scan=fd<1250""")
    src=sub(src,'if (first or scan or t>82) and d<1100',"""if (first or scan or t>82 or cfg.options and t>33 and fd<1250) and d<1100""")
    src=sub(src,'                    if d>455 then',"""                    if cfg.options and t>=(plan.placeUntil or 0) then
                        local ok=choose(first and 3 or 4,d/1100,min(1,(t-20)/64),bit(d<=455))
                        if ok then plan.placeUntil=t+1.65 else plan.nextEye=t+(first and 3.8 or 3.0) end
                    end
                    if t<plan.nextEye then
                        -- Continue to lane control when the actor defers placement.
                    elseif d>455 then""")
    src=sub(src,"hold=t+.72\n                        return 9","plan.placeUntil=nil;hold=t+.72\n                        return 9")
    src=sub(src,'if choice and high>-.23 then',"""local depart=choice and high>-.23
            if cfg.options and choice then
                depart=false
                if t>=(plan.checkRiver or 0) then
                    local early=t<cycle-1.5
                    depart=choose(2,dist(loc,choice.pt)/2530,(t-cycle+6.5)/10.5,need)
                    if not depart then
                        if early then plan.checkRiver=cycle-1.5 else plan.settled=cycle end
                    end
                end
            end
            if depart then""")
    src=sub(src,"    if plan.mode=='guard' and not best", """    if cfg.options and not plan.trip and fd<1250 and hp>.32 and (plan.mode~='guard' or hp>.58) then
        if t>=(plan.duelUntil or 0) then
            plan.press=choose(1,fd/1250,t%30/30,min(1,(fd-range)/600))
            plan.duelUntil=t+1.98
        end
        plan.mode=plan.press and 'press' or 'lane'
        plan.action=plan.mode
    end
    if plan.mode=='guard' and not best""")
    src=sub(src,'    if not recover then\n        local mk','    plan.action=nil\n    if not recover then\n        local mk')
    src=sub(src,"(plan.mode=='press' and .18 or plan.mode=='guard' and -.15 or 0)","(plan.action=='press' and .43 or plan.action=='lane' and -.18 or plan.mode=='press' and .18 or plan.mode=='guard' and -.15 or 0)")
    src=sub(src,'if hp>.24 or fd>680 then\n        local k,a=laneSpell()',"""if plan.action=='press' and not best and not reserve and not nearTower and threatened<2 and hp>.47
       and cd<.24 and soon>.83 and fd<range+68 and not foe:IsInvulnerable() and (ranged or hp>.63) then
        return hit(foe,7)
    end
    if hp>.24 or fd>680 then
        local k,a=laneSpell()""")
    src=sub(src,'if cd<.32 and fd<=range+stepIn and soon>(cfg.trade or 1.34)',"""if cd<.32 and fd<=range+stepIn and soon>(plan.action=='press' and .78 or plan.action=='lane' and 2.25 or cfg.trade or 1.34)""")
    src=sub(src,'if a and soon>.42 then',"if a and soon>(plan.action=='lane' and 1.54 or .42) then")
    return src
