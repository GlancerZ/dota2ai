-- Custom match adapter for Dragon Knight. We only query units in local visible
-- range and pass them through the same policy and delayed execute() as the other actors.
local dk,side,pid,origin,start,previous=nil,nil,nil,nil,nil,nil
local queue,cache={},{}
local frame=-1
local function GameTime() return GameRules:GetGameTime() end
local function order(kind,u,pos,a)
    local q={UnitIndex=dk:entindex(),OrderType=kind,Queue=false}
    if u then q.TargetIndex=u.raw:entindex() end
    if pos then q.Position=pos end
    if a then q.AbilityIndex=a:entindex() end
    ExecuteOrderFromTable(q)
end
local U={}
U.__index=U
local function proxy(raw)
    if not raw or raw:IsNull() then return nil end
    local u=cache[raw]
    if not u then u=setmetatable({raw=raw},U);cache[raw]=u end
    return u
end
function U:IsNull() return self.raw:IsNull() end
function U:IsAlive() return self.raw:IsAlive() end
function U:CanBeSeen() return self.raw==dk or self.seen==frame end
function U:GetUnitName()
    if self:IsNull() or not self:CanBeSeen() then return nil end
    return self.raw:GetUnitName()
end
function U:GetLocation() return self.raw:GetAbsOrigin() end
function U:GetHealth() return self.raw:GetHealth() end
function U:GetMaxHealth() return self.raw:GetMaxHealth() end
function U:IsInvulnerable() return self.raw:IsInvulnerable() end
function U:IsStunned() return self.raw:IsStunned() end
function U:IsHexed() return self.raw:IsHexed() end
function U:IsChanneling() return self.raw:IsChanneling() end
function U:IsUsingAbility() local a=self.raw:GetCurrentActiveAbility(); return a and a:IsInAbilityPhase() end
function U:IsSilenced() return self.raw:IsSilenced() end
function U:GetItemInSlot(i) return self.raw:GetItemInSlot(i) end
function U:GetMana() return self.raw:GetMana() end
function U:GetMaxMana() return self.raw:GetMaxMana() end
function U:GetLevel() return self.raw:GetLevel() end
function U:HasModifier(k) return self.raw:HasModifier(k) end
function U:GetAbilityByName(n) return self.raw:FindAbilityByName(n) end
function U:GetAttackPoint() return self.raw:GetAttackAnimationPoint() end
function U:GetSecondsPerAttack() return self.raw:GetSecondsPerAttack(false) end
function U:GetAttackProjectileSpeed() return self.raw:GetProjectileSpeed() end
function U:GetAttackRange() return self.raw:Script_GetAttackRange() end
function U:GetAttackDamage() return self.raw:GetAverageTrueAttackDamage(nil) end
function U:GetLastAttackTime() return self.raw:GetLastAttackTime() end
function U:GetAttackTarget()
    local target=self.raw:GetAttackTarget()
    return target and cache[target] or nil
end
function U:GetCurrentMovementSpeed() return self.raw:GetIdealSpeed() end
function U:GetActualIncomingDamage(x,kind)
    local a=self.raw:GetPhysicalArmorValue(false)
    return x*(1-0.06*a/(1+0.06*math.abs(a)))
end
-- Server script has no Bot API tracking-projectile list. Use visible attackers,
-- the regular windup forecast, and HP history without querying hidden missiles.
function U:GetIncomingTrackingProjectiles() return {} end
local function scan(r,enemy,category,valid)
    local a={}
    local filter=enemy and DOTA_UNIT_TARGET_TEAM_ENEMY or DOTA_UNIT_TARGET_TEAM_FRIENDLY
    local flags=DOTA_UNIT_TARGET_FLAG_FOW_VISIBLE+DOTA_UNIT_TARGET_FLAG_NO_INVIS
    local list=FindUnitsInRadius(side,dk:GetAbsOrigin(),nil,r,filter,category,flags,FIND_CLOSEST,false)
    for _,raw in ipairs(list) do
        if raw~=dk and raw:IsAlive() and valid(raw) then
            local u=proxy(raw)
            u.seen=frame
            a[#a+1]=u
        end
    end
    return a
end
function U:GetNearbyLaneCreeps(r,e)
    return scan(r,e,DOTA_UNIT_TARGET_BASIC,function(x) local n=x:GetUnitName(); return string.find(n,'^npc_dota_creep_goodguys') or string.find(n,'^npc_dota_creep_badguys') end)
end
function U:GetNearbyTowers(r,e)
    return scan(r,e,DOTA_UNIT_TARGET_BUILDING,function(x) return string.find(x:GetUnitName(),'_tower',1,true) end)
end
function U:GetNearbyHeroes(r,e)
    return scan(r,e,DOTA_UNIT_TARGET_HERO,function(x) return x:IsRealHero() end)
end
function U:Action_MoveToLocation(p) order(DOTA_UNIT_ORDER_MOVE_TO_POSITION,nil,p) end
function U:Action_ClearActions(stop) order(DOTA_UNIT_ORDER_STOP) end
function U:Action_AttackUnit(u,once) order(DOTA_UNIT_ORDER_ATTACK_TARGET,u) end
function U:Action_UseAbility(a) order(DOTA_UNIT_ORDER_CAST_NO_TARGET,nil,nil,a) end
function U:Action_UseAbilityOnLocation(a,p) order(DOTA_UNIT_ORDER_CAST_POSITION,nil,p,a) end
function U:Action_UseAbilityOnEntity(a,u) order(DOTA_UNIT_ORDER_CAST_TARGET,u,nil,a) end
function U:GetFriendlyMidTower()
    local a=scan(13000,false,DOTA_UNIT_TARGET_BUILDING,function(x)
        return string.find(x:GetUnitName(),'_tower1_mid',1,true)
    end)
    return a[1]
end
function U:GetFacing() return self.raw:GetAnglesAsVector().y end
-- INCLUDE_SHARED
local function runDK()
    if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return 0 end
    if not dk then
        pid=DRAFT[2][1]=='dragon_knight' and 0 or 1
        dk=PlayerResource:GetSelectedHeroEntity(pid)
        if not dk then return 0 end
        assert(dk:GetUnitName()=='npc_dota_hero_dragon_knight')
        side=dk:GetTeamNumber()
        origin=dk:GetAbsOrigin()
        start=GameTime()
        print(fmt('CS_START %d %.6f',pid,GameRules:GetDOTATime(false,false)))
    end
    local t=GameTime()-start
    local tick=math.floor(t*30+.5)
    if tick>=CONFIG.horizon*30 then return nil end
    if tick==frame then return 0 end
    frame=tick
    local bot=proxy(dk)
    if not dk:IsAlive() then previous=nil;queue={} end
    while #queue>0 and tick-queue[1].tick>=8 and t-queue[1].time>=8/30-.00012 do
        local q=table.remove(queue,1)
        if q.request.u then
            local u=q.request.u
            if not u:IsNull() and u:IsAlive() and dk:CanEntityBeSeenByMyTeam(u.raw) then u.seen=frame end
        end
        q.expired=tick-q.tick>11
        previous=execute(bot,pid,t,q,previous)
    end
    if tick%4==0 then
        local s=side==2 and 1 or -1
        local k,v=decide('hl3',bot,'dragon_knight',pid,t,origin,Vector(930*s,650*s,0),false)
        if k then
            queue[#queue+1]={time=t,tick=tick,sec=tick/4,kind=k,request=v}
            assert(#queue<=3)
        end
    end
    return 0
end

