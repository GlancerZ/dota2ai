    -- Optional private practice only. Navigation is toward known map landmarks.
    -- A pickup is requested only from current direct vision of a rune.
    if cfg.river and GetRuneStatus and GetRuneSpawnLocation and IsLocationVisible and
       bot.Action_PickUpRune and t>105 and t<277 and bot:IsAlive() then
        local cycle=t<181 and 120 or 240
        local lead=cfg.riverLead or 3
        if t>=cycle-lead and riverDone~=cycle and t<cycle+17 then
            if not riverTrip and not recover and hp>(cfg.riverHp or .51)
                and (cfg.riverTest or (not best and soon>.82 and not targetMe)) then
                local bestRoute,closest
                for _,rune in ipairs({RUNE_POWERUP_1,RUNE_POWERUP_2}) do
                    local pt=GetRuneSpawnLocation(rune)
                    if pt then
                        local d=dist(loc,pt)
                        local risky=visible(foe) and dist(foe:GetLocation(),pt)<d-160
                        if risky and not cfg.riverTest then d=d+758 end
                        if cfg.riverTest and ((id==0 and rune==RUNE_POWERUP_1) or (id~=0 and rune==RUNE_POWERUP_2)) then d=0 end
                        if not closest or closest>d then closest=d;bestRoute=rune end
                    end
                end
                if bestRoute and (closest<2520 or cfg.riverTest) then
                    riverTrip={rune=bestRoute,sent=0,next=0,arrival=t,cycle=cycle}
                    print(fmt('V5_LEAVE %d %d %d %.4f %.3f',id,step,bestRoute,closest,hp))
                end
            end
            if riverTrip and riverTrip.cycle~=cycle then riverTrip=nil end
            if riverTrip then
                local route=riverTrip.rune
                local pt=GetRuneSpawnLocation(route)
                local d=dist(loc,pt)
                local seen=IsLocationVisible(pt)
                local rune=seen and GetRuneStatus(route) or -1
                if step%3==0 then
                    print(fmt('V5_RUNE %d %d %d %.1f %d %d %s',id,step,route,d,bit(seen),rune,
                         tostring(seen and GetRuneType and GetRuneType(route) or -1)))
                end
                local empty=seen and rune==RUNE_STATUS_MISSING and t>cycle+.24
                if empty or hp<.29 or t-riverTrip.arrival>14 or (not cfg.riverTest and t<cycle-2 and best) then
                    print(fmt('V5_LAND %d %d %d %d %d %.1f',id,step,route,riverTrip.sent,bit(empty),d))
                    riverTrip=nil;riverDone=cycle
                elseif seen and rune==RUNE_STATUS_AVAILABLE and t>cycle-.05 and d<385 then
                    if t>=riverTrip.next then
                        riverTrip.next=t+.94;riverTrip.sent=riverTrip.sent+1
                        print(fmt('V5_TAKE %d %d %d %.1f',id,step,route,d))
                        return 4,{goal=pt,rune=route}
                    end
                    return
                elseif d>82 then
                    return walk(pt)
                else return end
            end
        else riverTrip=nil end
    end

