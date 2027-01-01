-- Server-side validation only. Detect clock transitions and ward expiry. Never used by the policy.
local gm=GameRules:GetGameModeEntity()
local function clock7()return GameRules:GetDOTATime(false,false) end
local marks={.25,89.5,91,119.85,120.2,125,179.8,180.3,239.8,240.2,244,299.8,300.2,359.8,360.2,363,479.8,480.2}
local idx=1
gm:SetContextThink('HL07Water',function()
    if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return .05 end
    local t=clock7()
    if idx>#marks then return end
    if t>=marks[idx] then
        local north,south,forest=0,0,0
        for _,v in ipairs(Entities:FindAllByClassname('dota_item_rune')) do
            local l=v:GetAbsOrigin()
            local kind='outside'
            if (l.x+1640)^2+(l.y-1112)^2<140^2 then north=north+1;kind='nw'
            elseif (l.x-1180)^2+(l.y+1216)^2<140^2 then south=south+1;kind='se'
            else forest=forest+1 end
            print(string.format('OB_SAMPLE -1 %.4f %s %d %.0f %.0f',t,kind,v:entindex(),l.x,l.y))
        end
        print(string.format('OB_TOTAL -1 %.4f %d %d %d',t,north,south,forest))
        idx=idx+1
    end
    return .025
end,.05)
ListenToGameEvent('npc_spawned',function(e)
    local u=e.entindex and EntIndexToHScript(e.entindex)
    if not u or u:IsNull() then return end
    local key=u:GetUnitName()
    if key~='npc_dota_observer_wards' and key~='npc_dota_sentry_wards' then return end
    local t0=clock7()
    gm:SetContextThink('HL07Lifespan'..e.entindex,function()
        if u:IsNull() or not u:IsAlive() then
            print(string.format('OB_EXPIRE -1 %s %d %.4f %.4f %.4f',key,e.entindex,t0,clock7(),clock7()-t0))
            return
        end
        return .05
    end,.08)
end,nil)

