    -- Spend a real scroll only after returning to the fountain or respawning.
    -- The SDK exposes allied towers even at long distance. No enemy state needed.
    if cfg.tp~=false and t>45 and t>nextTP and dist(loc,home)<1090 and not recover
        and hp>(cfg.tpHP or .70) and bot.GetItemInSlot and bot:GetMana()>=75 then
        local scroll=bot:GetItemInSlot(15)
        local target
        if GetTower and GetTeam and TOWER_MID_1 then
            target=GetTower(GetTeam(),TOWER_MID_1)
        elseif bot.GetFriendlyMidTower then
            target=bot:GetFriendlyMidTower()
        end
        nextTP=t+5
        if visible(target) and exists(scroll) and scroll:GetName()=='item_tpscroll'
            and scroll:IsFullyCastable() and not scroll:IsHidden() then
            local l=behind(target:GetLocation(),cfg.tpBack or 168)
            print(fmt('V5_RETURN %d %d %.1f %.1f %.2f %.1f',id,step,l.x,l.y,hp,bot:GetMana()))
            hold=t+.87
            return 9,{goal=l,mode='point',ability=scroll}
        end
        if cfg.collect then
            print(fmt('V5_NORETURN %d %d %d %d %d',id,step,bit(visible(target)),bit(exists(scroll)),bit(exists(scroll) and scroll:IsFullyCastable())))
        end
    end

