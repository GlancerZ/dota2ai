    -- Keep attack opportunities while valuing the next wave.  Distances are
    -- prospective points in public space. No server-side threat map is used.
    local threatened,botRange,focusFire,front,pokeZone,friend=0,0,false,0,0,0
    local nearTower=visible(tower)
    local turretAim=nearTower and tower:GetAttackTarget() or nil
    local targetMe=turretAim==bot
    local tanking=false
    for _,u in ipairs(own) do
        if visible(u) then
            if u==turretAim and u:GetHealth()>200 then tanking=true end
            if dist(loc,u:GetLocation())<545 then friend=friend+1 end
        end
    end
    for _,u in ipairs(enemy) do
        if visible(u) then
            local r=dist(loc,u:GetLocation())
            if u:GetAttackTarget()==bot and r<u:GetAttackRange()+215 then threatened=threatened+1 end
            if r<535 then pokeZone=pokeZone+1 end
        end
    end
    if fd<1500 then
        botRange=foe:GetAttackRange()
        focusFire=foe:GetAttackTarget()==bot
        if focusFire and fd<botRange+105 then front=1 end
    end
    local retreating=threatened>=(cfg.draw or 1) or (front>0 and hp<(cfg.soft or .57))
    local function unsafe(p)
        if not nearTower then return false end
        local r=dist(p,tower:GetLocation())
        if targetMe then return r<938 end
        if tanking and hp>(cfg.dive or .61) and friend>0 then return r<715 end
        return r<(cfg.edge or 865)
    end

