"""Trade only on public cues: enemy attack already released, attacking a creep,
relative health, lane support and whether a step will expose us to the enemy tower.
The reaction queue and farm/deny decisions always have precedence."""
from scripts.race import edit

sight="""    if cfg.counterHit and visible(foe) then
        if foe~=tradeFoe or now-tradeLatest>.19 then tradeStart=now end
        tradeFoe=foe;tradeLatest=now
    else tradeFoe=nil end
"""
policy="""        if cfg.counterHit and tradeFoe and fd<range+(cfg.walkUp or 260) then
            local avoid=foe.HasModifier and foe:HasModifier('modifier_windrunner_windrun')
            local time=foe:GetLastAttackTime()
            local fcd=time>=tradeStart and time<=now+.04 and time>0 and
                 max(0,time+foe:GetSecondsPerAttack()-foe:GetAttackPoint()-now) or 0
            local target=foe:GetAttackTarget()
            local busy=false
            if target~=nil and target~=bot then
                for _,list in ipairs({own,enemy}) do
                    for _,u in ipairs(list) do
                        if visible(u) and target==u then busy=true;break end
                    end
                end
            end
            local ratio=foe:GetHealth()/max(1,foe:GetMaxHealth())
            local opening=busy or fcd>(cfg.tradeClock or .49)
            local edge=hp-ratio
            local finish=ratio<.33 and edge>.06
            local need=max(0,fd-range)
            local timeToWalk=need/max(210,ms)
            local swing=max(cd,delay+timeToWalk)+point
            local lock=max(.1,period+(swing-delay-point))
            local enough=soon>(finish and .39 or max(.58,lock-(cfg.tradeOverlap or .23)))
            local closeRange=ranged and 73 or 80
            local angle=foe:GetLocation()
            local destination=behind(angle,max(65,range-(ranged and 89 or 45)))
            local under=nearTower and (dist(angle,tower:GetLocation())<782 or dist(destination,tower:GetLocation())<902)
            local exposed=threatened>=2 or targetMe or unsafe(loc) or unsafe(destination) or under
            local supported=(friend>=1 and pokeZone<=(ranged and 2 or 3)) or pokeZone==0
            local strong=finish or (edge>.18 and hp>.5) or (hp>.76 and supported)
            local compete=not avoid and enough and not exposed and hp>(cfg.tradeHp or .39)
               and (opening or strong or (supported and edge>-.095))
               and ((opening and supported) or strong or safe)
            if compete and cd<.36 and need<(finish and 133 or closeRange) then
                if cfg.tradeTrace then print(fmt('V5_COMMIT %d %d %.1f %.2f %.2f %.3f %.3f %d %d %d %d',id,step,fd,hp,ratio,soon,fcd,bit(busy),threatened,pokeZone,friend)) end
                return hit(foe,7)
            end
            if compete and cfg.walkTrade and need>=closeRange and t>=walkAt and
               (opening or finish) and (supported or finish) and cd<.52 and
               (not intercept or deadline>.68) and (hp>.54 or finish) and soon>1.3+timeToWalk
               and (ranged or fd<406) and (not focus or dist(focus:GetLocation(),destination)<range+168) then
                if cfg.tradeTrace then print(fmt('V5_PRESS %d %d %.1f %.2f %.2f %.3f %.3f %d %d %d %d',id,step,fd,hp,ratio,soon,fcd,bit(busy),threatened,pokeZone,friend)) end
                return walk(destination)
            end
            if cfg.tradeTrace and cfg.trimTrade and cd<.32 and fd<=range+stepIn and soon>(cfg.trade or 1.34)
               and safe and not nearTower and hp>.26 then
                print(fmt('V5_PASS %d %d %.1f %.2f %.2f %.3f %.3f %d %d %d %d',id,step,fd,hp,ratio,soon,fcd,bit(busy),threatened,pokeZone,friend))
            end
        end
"""
def augment(src):
    k='local lastMode=0'
    s=edit(src,k,k+'\nlocal tradeFoe,tradeStart,tradeLatest=nil,0,-100')
    k='    local fd=visible(foe) and dist(loc,foe:GetLocation()) or 9999'
    s=edit(s,k,k+'\n'+sight)
    orig=[l for l in s.splitlines() if 'cd<.32 and fd<=range+stepIn and soon>' in l and 'cfg.sidestepTrace' not in l]
    assert len(orig)==1
    return edit(s,orig[0],policy+orig[0].replace('if ','if not (cfg.counterHit and cfg.trimTrade) and ',1))
