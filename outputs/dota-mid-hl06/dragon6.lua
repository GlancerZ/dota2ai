-- Adapter used only by Dragon Knight in this private game mode. Never give hidden
-- enemy locations to the policy. A pickup targets only an entity in a visible cell.
function U:PublicWards()
    local list=FindUnitsInRadius(side,dk:GetAbsOrigin(),nil,1150,DOTA_UNIT_TARGET_TEAM_ENEMY,
        DOTA_UNIT_TARGET_OTHER+DOTA_UNIT_TARGET_BASIC,DOTA_UNIT_TARGET_FLAG_FOW_VISIBLE+DOTA_UNIT_TARGET_FLAG_MAGIC_IMMUNE_ENEMIES,FIND_CLOSEST,false)
    local wards={}
    for _,v in ipairs(list) do
        if v:IsAlive() and dk:CanEntityBeSeenByMyTeam(v) then
            local key=v:GetUnitName()
            if key=='npc_dota_observer_wards' or key=='npc_dota_sentry_wards' then
                local u=proxy(v);u.seen=frame;wards[#wards+1]=u
            end
        end
    end
    return wards
end
function U:PublicRune(pt)
    if not IsLocationVisible(side,pt) then return nil end
    for _,item in pairs(Entities:FindAllByClassname('dota_item_rune')) do
        local pos=item:GetAbsOrigin()
        if (pos.x-pt.x)^2+(pos.y-pt.y)^2<140^2 and IsLocationVisible(side,pos) then return item end
    end
end
function U:Action_PickUpRune(r)
    if r and not r:IsNull() and IsLocationVisible(side,r:GetAbsOrigin()) then
        order(DOTA_UNIT_ORDER_PICKUP_RUNE,{raw=r})
    end
end
