-- Private 1v1 practice. The user must explicitly start the session.
-- Observe only the local roster during setup. Never give a human a hero order.
local allowed={puck=true,nevermore=true,dragon_knight=true,windrunner=true,void_spirit=true,ember_spirit=true}
local function person(pid)
    return PlayerResource.IsFakeClient and PlayerResource:IsFakeClient(pid)==false
end
local function occupants()
    if not PlayerResource.IsFakeClient then return nil end
    local human,team,other,occupied=nil,nil,nil,0
    for j=0,23 do
        if PlayerResource:IsValidPlayerID(j) then
            local side=PlayerResource:GetTeam(j)
            if side==2 or side==3 then
                occupied=occupied+1
                if person(j) then
                    if human~=nil then return nil end
                    human=j;team=side
                elseif PlayerResource:IsFakeClient(j)==true then
                    if other then return nil end
                    other=side
                else return nil end
            end
        end
    end
    if human==nil or occupied>2 or other==team then return nil end
    return human,team,other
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
    GameRules:SetCreepSpawningEnabled(true)
    local mode=GameRules:GetGameModeEntity()
    mode:SetBotThinkingEnabled(true)
    HL05RegisterDragon()
    local requested,enabled=false,false
    local function enablePractice()
        if enabled then return end
        enabled=true
        Tutorial:StartTutorialMode()
    end
    local function begin(client)
        if requested or not allowed[practiceHero] then return end
        if GameRules:State_Get()>=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return end
        local human,team,other=occupants()
        if human==nil or other~=nil or (client~=nil and client~=human) then return end
        local seat=team==2 and 3 or 2
        if PlayerResource:GetPlayerCountForTeam(seat)~=0 then return end
        local opposite=PlayerResource:GetSelectedHeroEntity(human)
        local name='npc_dota_hero_'..practiceHero
        if opposite and not opposite:IsNull() and opposite:GetUnitName()==name then
            name=practiceHero=='puck' and 'npc_dota_hero_nevermore' or 'npc_dota_hero_puck'
        end
        requested=true
        print('HL_READY '..human..' '..team)
        enablePractice()
        local ok=Tutorial:AddBot(name,'mid','passive',seat==2)
        if ok==false then print('HL05 unable to enroll');return end
        print('HL_ROOM '..seat..' '..name)
        local n,started=0,false
        local function tick()
            n=n+1
            local phase=GameRules:State_Get()
            if phase>=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then
                if phase==DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then GameRules:SetCreepSpawningEnabled(true) end
                return nil
            end
            local current,t,b=occupants()
            if current~=human or t~=team or n>48 then return nil end
            if b==seat and n>=8 and not started and PlayerResource:GetPlayerCountForTeam(seat)==1 then
                started=true
                print('HL_BEGIN '..human..' '..seat)
                Tutorial:ForceGameStart()
            end
            if b==seat and n>12 and phase==DOTA_GAMERULES_STATE_CUSTOM_GAME_SETUP then
                GameRules:FinishCustomGameSetup()
            end
            return .25
        end
        mode:SetContextThink('HL05Ready',tick,.1)
    end
    if Convars and Convars.RegisterCommand and Convars.GetDOTACommandClient then
        Convars:RegisterCommand('hl05_start',function()
            local player=Convars:GetDOTACommandClient()
            if player==nil then begin(nil)
            elseif player.GetPlayerID and (not player.IsNull or not player:IsNull()) then
                begin(player:GetPlayerID())
            end
        end,'Start the private HL05 mid lane practice',0)
    end
    if ListenToGameEvent then
        ListenToGameEvent('player_chat',function(event)
            if event and event.text=='-hl05' then
                local p=tonumber(event.playerid)
                if p and p>=0 and p<24 then begin(p) end
            end
        end,nil)
    end
end
