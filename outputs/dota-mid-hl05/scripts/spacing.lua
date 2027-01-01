    local exposed=friend==0 and (front>0 or fd<botRange+145)
    local danger=unsafe(loc) or targetMe
    if retreating and not danger and soon>(cfg.flee or .66) and (threatened>0 or hp<.44) then
        if hp<.35 or cd>.20 or threatened>=2 or fd<botRange or not ranged then
            return walk(behind(loc,285+min(threatened,3)*40))
        end
    end
    if fd<1250 and not foe:IsInvulnerable() then
        if fd<(ranged and range-10 or 395) and castAt<t then
            local a,style=duelSpell()
            if a and soon>.42 then
                return use(a,style)
            end
        end
        local free=pokeZone==0 or (pokeZone<=1 and (friend>1 or hp>.65))
        local armed=hp>foe:GetHealth()/max(1,foe:GetMaxHealth())+(cfg.edgeHp or .14)
        local safe=(free or armed or hp>(cfg.bold or .83) or (not ranged and hp>.53 and friend>0))
        local stepIn=(ranged and cfg.pressStep or cfg.meleeStep) or (ranged and 60 or 24)
        if cd<.32 and fd<=range+stepIn and soon>(cfg.trade or 1.34) and safe and not nearTower and hp>.26 then
            return hit(foe,7)
        end
        if ranged and fd<max(320,range-(cfg.standoff or 96)) and (soon>.28 or hp<.45) then
            return walk(behind(loc,255))
        end
        if hp<.42 and fd<455 and #own<2 and soon>.25 then return walk(home) end
    end
    if not focus then
        if nearTower or (fd<botRange+175 and friend==0) then return walk(behind(loc,320)) end
        -- The next wave is currently out of sight. Meet it from the friendly ramp.
        local center=Vector(-180,-110,0)
        if dist(loc,center)<1750 and (#own==0 or hp<.43) then
            local l=behind(center,520)
            if dist(loc,l)>160 then return walk(l) end
            return
        end
        return walk(goal)
    end
    local target=focus:GetLocation()
    if not ranged then
        local reachTime=(dist(loc,target)-range)/ms
        local lead=(cfg.prep or .43)+max(0,reachTime)*.55
        if (soon>lead and fd<970) or (exposed and soon>lead-.25) then
            local s=(cfg.offset or 420)
            if exposed or hp<.41 or (botRange>380 and front>0) then s=s+(cfg.shy or 150) end
            stand=behind(target,s)
        elseif soon<lead and not unsafe(target) then
            stand=behind(target,min(range*.53,93))
        end
    else
        if fd<botRange+90 and (soon>.62 or hp<.5) then
            stand=behind(target,range-25)
        elseif soon>1.55 and fd<1000 then
            -- Favor own high ground over standing in the river between attacks.
            stand=behind(target,range-45)
        end
    end
    if unsafe(stand) then return walk(behind(loc,180)) end
    if dist(loc,stand)>(ranged and 83 or 62) then return walk(stand) end
end

