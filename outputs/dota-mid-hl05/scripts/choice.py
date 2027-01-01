"""At most one timing comparison per visible creep. A real shot now vs. holding for
one ordinary decision. Training assignment comes from pre-generated independent bits.
The deterministic client contains only the learned preference, never randomization."""
from scripts.race import edit

mark="""        if (cfg.exploreChoice or cfg.chooseNow) and not m.tested and not m.attempt and
           (k==5 or soon>=(cfg.reserve or .93)) and h<=268 and d<1090 and eta<1.96 and
           z>-.32 and z<1.61 and gone<.78 and early<.72 and hit0>.185 then
            -- Collect the original candidate independently of the final action rank.
            local legal=fire or (likely and wait<=take and z>=-.46 and z<=1.42)
            if (not fire or gone>.24 or hit0<.73) and
               (legal or (wait-take<.24 and hit0>.27 and z<1.47 and early<=threshold+.29)) then
                local quality=(k==5 and 1.25 or 0)+take+.20*risk
                local x={bit(legal),bit(k==6),bit(ranged),hit0,early,gone,hit1,early1,gone1,hit0-hit1,
                    wait-take,risk,z,dmg,eta,extra,air/dmg,slope*eta/dmg,rawTemp,h/dmg,
                    p.z-loc.z,bit(u:GetAttackRange()>320),n,cd,bit(fire),min(5,soon)}
                local pick={unit=u,kind=k,m=m,x=x,loc=p,h=h,priority=quality}
                if legal then
                    prompts[u]=pick
                elseif not extraChoice or extraChoice.priority<quality then extraChoice=pick end
            end
        end
""".replace('rawTemp','predicted/dmg')
turn="""    if (cfg.exploreChoice or cfg.chooseNow) and t>=hold and not recover then
        local pick=prompts[best]
        if not best then pick=extraChoice end
        if pick then
            local x=pick.x
            local base=x[1]==1
            local nowHit=base
            pick.m.tested=true
            -- DECIDE
            if nowHit then
                return hit(pick.unit,pick.kind)
            elseif base then
                return
            end
            -- Declining an additional attack lets the baseline make its own
            -- normal movement / wait / trade decision.
        end
    end
"""
random="""            choiceIndex=choiceIndex+1
            local token=string.sub(cfg.exploreChoice,choiceIndex,choiceIndex)
            if token~='1' and token~='0' then error('choice tape exhausted') end
            nowHit=token=='1'
            local data={}
            for j,v in ipairs(x) do data[j]=fmt('%.5f',v) end
            print(fmt('V5_WINDOW %d %d %d %d %d %d %.0f %.0f %.0f %s',id,step,pick.m.uid,pick.kind,
                choiceIndex,bit(nowHit),pick.loc.x,pick.loc.y,pick.h,table.concat(data,' ')))
"""
trained="""            if cfg.chooseNow then
                local advantage=preferAttack(x)
                local minimum=cfg.choiceValue or .04
                if advantage>minimum then nowHit=true elseif advantage<(-minimum) then nowHit=false end
                if nowHit~=base and cfg.choiceTrace then
                    print(fmt('V5_CHANGE %d %d %d %d %d %.5f',id,step,pick.m.uid,pick.kind,bit(nowHit),advantage))
                end
            end
"""
fields='base friendly ranged hit early gone later soonEarly soonGone drop margin risk z dmg eta extra air slope forecast hp elevation caster sources cooldown fire soon'.split()
def augment(s,code=None):
    key='    local function consider(u,k)'
    s=edit(s,key,'    local prompts,extraChoice={},nil\n'+key)
    key='        if k==5 and not fire and (not likely or wait>take)'
    s=edit(s,key,mark+key)
    key='    if best then\n        if option then '
    s=edit(s,key,edit(turn,'            -- DECIDE',random if code is None else trained)+key)
    prefix='local choiceIndex=0\n' if code is None else code+'\n'
    if code is not None:
        s=s.replace('(cfg.exploreChoice or cfg.chooseNow)','cfg.chooseNow')
        assert 'exploreChoice' not in s and 'choiceIndex' not in s
    return prefix+s
