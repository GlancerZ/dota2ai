-- Private addon only. The owner chooses the bot's hero in the first line.
-- Never issue a lobby, draft, movement or combat order on behalf of a human.
local allowed={puck=true,nevermore=true,dragon_knight=true,windrunner=true,void_spirit=true,ember_spirit=true}
local function person(pid)
    return PlayerResource.IsFakeClient and PlayerResource:IsFakeClient(pid)==false
end
local function seats()
    if not PlayerResource.IsFakeClient then return nil end
    local human,team,total,bots=nil,nil,0,0
    for j=0,23 do
        if PlayerResource:IsValidPlayerID(j) then
            local t=PlayerResource:GetTeam(j)
            if t==2 or t==3 then
                total=total+1
                if person(j) then
                    if human then return nil end
                    human,team=j,t
                else bots=bots+1 end
            end
        end
    end
    if not human or total>2 then return nil end
    return human,team,bots
end
local function request()
    local pid,team,bots=seats()
    if pid==nil or bots~=0 or not allowed[practiceHero] then return false end
    local target=team==2 and 3 or 2
    if PlayerResource:GetPlayerCountForTeam(target)~=0 then return false end
    local opposing=PlayerResource:GetSelectedHeroEntity(pid)
    local name='npc_dota_hero_'..practiceHero
    if opposing and not opposing:IsNull() and opposing:GetUnitName()==name then
        name=(practiceHero=='puck') and 'npc_dota_hero_nevermore' or 'npc_dota_hero_puck'
    end
    Tutorial:AddBot(name,'mid','passive',target==2)
    print('HL_ROOM '..target..' '..name)
    return true
end
function Precache(ctx) end
function Activate()
    GameRules:SetCustomGameTeamMaxPlayers(2,1)
    GameRules:SetCustomGameTeamMaxPlayers(3,1)
    for n=6,13 do GameRules:SetCustomGameTeamMaxPlayers(n,0) end
    GameRules:SetCustomGameSetupAutoLaunchDelay(8)
    GameRules:SetCustomGameSetupTimeout(60)
    GameRules:SetPreGameTime(10)
    GameRules:SetStrategyTime(1)
    GameRules:SetShowcaseTime(1)
    Tutorial:StartTutorialMode()
    GameRules:SetCreepSpawningEnabled(true)
    local mode=GameRules:GetGameModeEntity()
    mode:SetBotThinkingEnabled(true)
    HL05RegisterDragon()
    local requested=false
    local function check()
        local phase=GameRules:State_Get()
        if phase>=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then
            if phase==DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then GameRules:SetCreepSpawningEnabled(true) end
            return nil
        end
        if not requested then requested=request() end
        return .25
    end
    mode:SetContextThink('HL05Enroll',check,.12)
end

