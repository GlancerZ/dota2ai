-- Isolated server-side event log. This module returns no game data to either bot.
local function startObserver(trace)
    local gm=GameRules:GetGameModeEntity()
    local function clock() return GameRules:GetDOTATime(false,false) end
    local function get(id) if id and id>0 then return EntIndexToHScript(id) end end
    local function player(u)
        if u and not u:IsNull() and u.IsRealHero and u:IsRealHero() then return u:GetPlayerOwnerID() end
        return -1
    end
    local function creep(u)
        if not u or u:IsNull() or not u.GetUnitName then return false end
        return string.match(u:GetUnitName(),'^npc_dota_creep_goodguys') or string.match(u:GetUnitName(),'^npc_dota_creep_badguys')
    end
    local function log(...) print(string.format(...)) end
    local function damage(_,e)
        local v=get(e.entindex_victim_const)
        if player(v)>=0 and e.damage>0 then
            local source=get(e.entindex_attacker_const)
            local kind=player(source)>=0 and 1 or (creep(source) and 2 or (source and source.IsTower and source:IsTower() and 3 or 0))
            log('OB_HURT %d %.5f %d %.2f %d %d',player(v),clock(),v:GetHealth(),e.damage,kind,e.entindex_inflictor_const or -1)
        end
        local caster=get(e.entindex_attacker_const)
        local inf=get(e.entindex_inflictor_const)
        if player(caster)>=0 and inf and inf.GetAbilityName and (creep(v) or player(v)>=0) then
            log('OB_SPELL %d %.5f %d %d %d %.2f %s',player(caster),clock(),v:entindex(),player(v),v:GetHealth(),e.damage,inf:GetAbilityName())
        end
        if creep(v) then
            local a=get(e.entindex_attacker_const)
            local p=player(a)
            if p>=0 then
                log('OB_DAMAGE %d %.5f %d %d %d %.1f %d %d',p,clock(),v:entindex(),v:GetTeamNumber(),v:GetHealth(),e.damage,e.entindex_inflictor_const or -1,e.damagetype_const or -1)
            end
        end
        return true
    end
    local function orders(_,e)
        if e.order_type==DOTA_UNIT_ORDER_ATTACK_TARGET and e.units then
            local a=get(e.units['0'])
            local p=player(a)
            local u=get(e.entindex_target)
            if p>=0 and creep(u) then
                local l=u:GetAbsOrigin()
                log('OB_ORDER %d %.5f %d %d %d %.1f %.1f',p,clock(),u:entindex(),u:GetTeamNumber(),u:GetHealth(),l.x,l.y)
            end
        end
        return true
    end
    -- Entity-derived XP snapshots are for postgame validation only.
    local milestone=0
    gm:SetContextThink('hlScore',function()
        if GameRules:State_Get()==DOTA_GAMERULES_STATE_GAME_IN_PROGRESS and clock()+.0002>=milestone then
            for p=0,1 do
                local unit=PlayerResource:GetSelectedHeroEntity(p)
                if unit and unit.GetCurrentXP then
                    log('OB_XP %d %.5f %d %d %d',p,clock(),milestone,unit:GetCurrentXP(),unit:GetLevel())
                end
            end
            milestone=milestone+30
        end
        return .025
    end,.025)
    if trace then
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
    end
    ListenToGameEvent('dota_player_used_ability',function(e)
        if e.PlayerID and e.abilityname then
            log('OB_CAST %d %.5f %s',e.PlayerID,clock(),e.abilityname)
        end
    end,nil)
    gm:SetDamageFilter(damage,gm)
    gm:SetExecuteOrderFilter(orders,gm)
    ListenToGameEvent('entity_killed',function(e)
        local u=get(e.entindex_killed)
        if creep(u) then
            local a=get(e.entindex_attacker)
            local p=player(a)
            local l=u:GetAbsOrigin()
            log('OB_END %d %.5f %d %d %d %d %.1f %.1f',p,clock(),u:entindex(),u:GetTeamNumber(),e.entindex_attacker or -1,e.entindex_inflictor or -1,l.x,l.y)
        end
    end,nil)
end
