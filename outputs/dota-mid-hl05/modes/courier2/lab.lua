function Precache(ctx) end
function Activate()
  ListenToGameEvent('dota_rune_activated_server',function(e)
    print('OB_GRAB '..tostring(e.PlayerID or e.player_id or -1)..' '..GameRules:GetDOTATime(false,false)..' '..tostring(e.rune or e.rune_type or -1))
  end,nil)
  local last=-1
  GameRules:GetGameModeEntity():SetContextThink('stockVisibility',function()
    if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return .2 end
    local t=GameRules:GetDOTATime(false,false)
    if t-last>=1 and t>=103 and t<=275 then
        last=t
        local water=Entities:FindAllByClassname('dota_item_rune')
        for _,r in pairs(water or {}) do
            local l=r:GetAbsOrigin()
            local n=r.GetRuneType and r:GetRuneType() or -1
            print(string.format('OB_RIVER -1 %.4f %d %.0f %.0f %s',t,r:entindex(),l.x,l.y,tostring(n)))
        end
    end
    return .2
  end,.03)
  print("MOD_OK activate")
  GameRules:SetCustomGameTeamMaxPlayers(2,1)
  GameRules:SetCustomGameTeamMaxPlayers(3,1)
  for i=6,13 do GameRules:SetCustomGameTeamMaxPlayers(i,0) end
  print("MOD_OK teams",GameRules:GetCustomGameTeamMaxPlayers(2),GameRules:GetCustomGameTeamMaxPlayers(3))
  GameRules:SetCustomGameSetupAutoLaunchDelay(1)
  GameRules:SetCustomGameSetupTimeout(3)
  GameRules:SetPreGameTime(10)
  GameRules:SetStrategyTime(1)
  GameRules:SetShowcaseTime(1)
  Tutorial:StartTutorialMode()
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


  GameRules:SetCreepSpawningEnabled(true)
  GameRules:GetGameModeEntity():SetBotThinkingEnabled(true)
  local i=0
  local function tick()
    local state=GameRules:State_Get()
    i=i+1
    local a,b=PlayerResource:GetPlayerCountForTeam(2),PlayerResource:GetPlayerCountForTeam(3)
    if i<16 or i%60==0 then print("MID_DEBUG",state,a,b,i) end
    local heroA="npc_dota_hero_"..DRAFT[2][1]
    local heroB="npc_dota_hero_"..DRAFT[3][1]
    if i==2 then
      print("MOD_OK populate")
      Tutorial:AddBot(heroA,"mid","passive",true)
      Tutorial:AddBot(heroB,"mid","passive",false)
    end
    if i==5 then
      print("MID_GO",a,b)
      Tutorial:ForceGameStart()
    end
    if i==10 then GameRules:SetCreepSpawningEnabled(true) end
    if state==DOTA_GAMERULES_STATE_CUSTOM_GAME_SETUP and i>8 then GameRules:FinishCustomGameSetup() end
    if state<DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return .5 end
    print("MID_LIVE",state,a,b)
  end
  GameRules:GetGameModeEntity():SetContextThink('midtick',tick,0.1)
end
