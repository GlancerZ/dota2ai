-- The caller supplies DotaTime(), never wall time. One pending, immutable decision per bot.
-- New information may invalidate a command. It may never accelerate or retarget it.
local function newReaction(minimum, jitter, seed)
    assert(minimum>=200 and minimum<=1000 and jitter>=0 and jitter<=300)
    local queued=nil
    local rng=seed
    local gate={}
    local function setTarget(q,unit)
        if not unit or not unit:CanBeSeen() or not unit:IsAlive() then return false end
        local v=unit:GetLocation()
        q.target,q.x,q.y=unit,v.x,v.y
        return true
    end
    local function snapshot(v)
        return Vector(v.x,v.y,v.z)
    end
    -- A plan with kind 'blink_control' requires an already visible, preselected target.
    -- No policy in the last-hit curriculum initiates a hero spell or buys items.
    function gate:plan(now,kind,unit,point,ability,follow)
        if queued then return false end
        local q={at=now,last=now,kind=kind,ability=ability,follow=follow}
        if kind=='attack' or kind=='control' or kind=='blink_control' then
            if not setTarget(q,unit) then return false end
        end
        if kind=='move' or kind=='blink_control' then q.point=snapshot(point) end
        if kind=='control' or kind=='blink_control' then
            if not ability or (kind=='blink_control' and not follow) then return false end
        elseif kind~='attack' and kind~='move' and kind~='wait' then return false end
        rng=(rng*16807)%2147483647
        q.ms=minimum+math.floor((jitter+1)*rng/2147483647)
        queued=q
        return true
    end
    function gate:pending() return queued~=nil end
    local function legalCast(b,ability)
        if not ability or not ability:IsFullyCastable() then return false end
        if string.sub(ability:GetName(),1,5)=='item_' then return not b:IsMuted() end
        return not b:IsSilenced()
    end
    function gate:poll(now,bot)
        local q=queued
        if not q then return nil end
        local age=(now-q.at)*1000
        local function finish(applied)
            queued=nil
            return {kind=q.kind,ms=q.ms,age=age,ok=applied}
        end
        if now<q.last or not bot:IsAlive() then return finish(false) end
        if q.target then
            local u=q.target
            if (u.IsNull and u:IsNull()) or not u:CanBeSeen() or not u:IsAlive() then
                return finish(false)
            end
            if q.kind~='attack' then
                -- Cancel the old aim on a visible discontinuity, including a blink into range.
                local v=u:GetLocation()
                local limit=math.max(45,1.35*math.max(150,u:GetCurrentMovementSpeed())*(now-q.last)+12)
                if now-q.last>.15 or (v.x-q.x)^2+(v.y-q.y)^2>limit^2 then
                    return finish(false)
                end
                q.x,q.y=v.x,v.y
            end
        end
        q.last=now
        if age<q.ms then return nil end
        if bot:IsStunned() or bot:IsHexed() or bot:IsChanneling() then return finish(false) end
        if q.kind=='attack' then
            if q.target:IsInvulnerable() or bot:IsDisarmed() or
               GetUnitToUnitDistance(bot,q.target)>bot:GetAttackRange()+120 then return finish(false) end
            bot:Action_AttackUnit(q.target,true)
        elseif q.kind=='wait' then
            bot:Action_ClearActions(true)
        elseif q.kind=='move' then
            bot:Action_MoveToLocation(q.point)
        elseif q.kind=='blink_control' then
            if not legalCast(bot,q.ability) or not legalCast(bot,q.follow) or
              GetUnitToLocationDistance(bot,q.point)>q.ability:GetCastRange() then return finish(false) end
            bot:Action_UseAbilityOnLocation(q.ability,q.point)
            -- Only this precommitted second key may use the short interval.
            -- Keep the same target and require the blink to have actually landed.
            local first={kind=q.kind,ms=q.ms,age=age,ok=true}
            q.kind,q.at,q.ms,q.ability='follow',now,100,q.follow
            return first
        else
            if q.kind=='follow' and GetUnitToLocationDistance(bot,q.point)>100 then return finish(false) end
            if q.target:IsInvulnerable() or not legalCast(bot,q.ability) or
               GetUnitToUnitDistance(bot,q.target)>q.ability:GetCastRange() then return finish(false) end
            bot:Action_UseAbilityOnEntity(q.ability,q.target)
        end
        return finish(true)
    end
    return gate
end
