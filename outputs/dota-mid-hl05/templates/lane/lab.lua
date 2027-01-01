function Precache(ctx) end
function Activate()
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
