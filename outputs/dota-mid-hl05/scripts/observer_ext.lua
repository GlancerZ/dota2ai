    -- This thread publishes no state to a player. A replay join reconstructs
    -- what happened to the visible target after each decision, even without an order.
    local previous=-9
    gm:SetContextThink('hlPositions',function()
        if GameRules:State_Get()==DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then
            local t=clock()
            local frame=math.floor(t*30+.5)
            if frame-previous>=2 then
                previous=frame
                local units=FindUnitsInRadius(2,Vector(0,0,0),nil,5150,DOTA_UNIT_TARGET_TEAM_BOTH,
                    DOTA_UNIT_TARGET_BASIC,DOTA_UNIT_TARGET_FLAG_NONE,FIND_ANY_ORDER,false)
                for _,u in ipairs(units) do
                    if creep(u) and u:IsAlive() and u:GetHealth()<=290 then
                        local q=u:GetAbsOrigin()
                        log('OB_FRAME -1 %d %d %d %d %.0f %.0f',frame,u:entindex(),u:GetTeamNumber(),u:GetHealth(),q.x,q.y)
                    end
                end
            end
        end
        return .025
    end,.025)
