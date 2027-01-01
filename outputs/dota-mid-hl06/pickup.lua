-- The local Bot VM sometimes maps both power-rune pickup orders to the NW entity.
-- Translate an existing pickup only when the requested rune is on the other bank.
-- The policy only emits pickup orders within 260; allow normal travel during its delay.
local function repairPickup(e)
    if not e.units or e.order_type~=DOTA_UNIT_ORDER_PICKUP_RUNE then return true end
    local hero=e.units['0'] and EntIndexToHScript(e.units['0'])
    if not hero or hero:IsNull() or not hero:IsRealHero() then return true end
    local team=hero:GetTeamNumber()
    local here=hero:GetAbsOrigin()
    local function nearby(rune)
        if not rune or rune:IsNull() or rune:GetClassname()~='dota_item_rune' then return false end
        local pt=rune:GetAbsOrigin()
        if (pt.x+1640)^2+(pt.y-1112)^2>140^2 and (pt.x-1180)^2+(pt.y+1216)^2>140^2 then return false end
        return (pt.x-here.x)^2+(pt.y-here.y)^2<385^2 and IsLocationVisible(team,pt)
    end
    if e.entindex_target and e.entindex_target>0 and nearby(EntIndexToHScript(e.entindex_target)) then return true end
    for _,rune in ipairs(Entities:FindAllByClassname('dota_item_rune')) do
        if nearby(rune) then
            print('OB_REDIRECT '..hero:GetPlayerOwnerID()..' '..GameRules:GetDOTATime(false,false)..' '..tostring(e.entindex_target)..' '..rune:entindex())
            e.entindex_target=rune:entindex()
            return true
        end
    end
    return false
end

