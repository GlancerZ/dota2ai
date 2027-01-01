"""Observe the unchanged pre-swing picture once or twice after queuing an attack.
Estimation uses only a fresh snapshot from the same local player."""
def instrument(src):
    def replace(a,b):
        nonlocal src
        assert src.count(a)==1,a
        src=src.replace(a,b)
    key='        local w=cfg.physics or .76'
    replace(key,'''        if k==5 and m.attempt and m.eta and heldUnit==u and t<hold and t-m.attempt<=.274 and
           t-m.attempt>.12 and (cfg.collect or cfg.abortWindup) then
            local dt=t-m.attempt
            local due=max(.08,m.eta-dt)
            local f,b,a,nextContact,swings,flight=forecast(u,own,allies,due)
            local rounded=(h-.76*f-.24*due*slope)/dmg
            local goneNow,hitNow,earlyNow=timing(features(h,dmg,due,b,f,a,slope,flight,nextContact,swings,0,0,ranged,k,p.z-loc.z,d))
            if cfg.collect then
                print(fmt('V5_PENDING %d %d %d %d %.3f %d %.1f %.1f %.1f %.1f %.2f %.3f %d %.3f %.3f %.3f %.3f %.1f %.1f',
                    id,step,m.uid,math.floor(30*dt+.5),due,h,dmg,b,f,a,slope,nextContact,swings,goneNow,hitNow,earlyNow,rounded,flight,extra))
            end
            -- WINDUP_DECISION
        end
        if k==5 and t>=hold then m.eta=eta end
'''+key)
    return src
