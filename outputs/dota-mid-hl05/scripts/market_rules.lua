  -- Secondary scenario. Restore the game's own passive clock and one live
  -- courier per team after the opening checkout, never grant cash or items.
  local mode=GameRules:GetGameModeEntity()
  if mode.SetUseDefaultDOTARuneSpawnLogic then mode:SetUseDefaultDOTARuneSpawnLogic(true) end
  mode:SetContextThink('restoreMatchEconomy',function()
    if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS or
       GameRules:GetDOTATime(false,false)<.42 then return .03 end
    mode:SetFreeCourierModeEnabled(true)
    GameRules:SetGoldPerTick(1)
    GameRules:SetGoldTickTime(2/3)
    for i=0,1 do
        local player=PlayerResource:GetPlayer(i)
        local hero=PlayerResource:GetSelectedHeroEntity(i)
        if player and hero and player.CheckForCourierSpawning then
            local found=false
            local own=FindUnitsInRadius(hero:GetTeamNumber(),hero:GetAbsOrigin(),nil,30000,
               DOTA_UNIT_TARGET_TEAM_FRIENDLY,DOTA_UNIT_TARGET_BASIC,DOTA_UNIT_TARGET_FLAG_INVULNERABLE,FIND_CLOSEST,false)
            for _,u in ipairs(own) do
                if u.IsCourier and u:IsCourier() then found=true;break end
            end
            if not found then player:CheckForCourierSpawning(hero) end
        end
        print('OB_ECON '..i..' '..GameRules:GetDOTATime(false,false))
    end
  end,.03)

