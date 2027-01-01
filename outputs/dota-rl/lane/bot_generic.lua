-- CONFIG is embedded in this slot's Lua file before the game starts.
-- Only the attack/wait decision is learned. Navigation and target selection are scripted.
local tick, clock, finished, lastAttack = -1000, -1000, false, -1000
local prev, prevHP, prevTime = nil, 0, 0
local rand, name, role, lane, w, start, baseHits
local gate
local function choose(p)
    rand = (rand * 16807) % 2147483647
    if rand / 2147483647 < p then return 1 end
    return 0
end
function Think()
    local bot, now, stage = GetBot(), DotaTime(), GetGameState()
    if not bot or finished or (now<tick and not (gate and gate:pending())) then return end
    tick = now + 0.11
    local id, team = bot:GetPlayerID(), GetTeam()
    if not role then
        name = string.gsub(bot:GetUnitName(),"^npc_dota_hero_", "")
        role = CONFIG.roles[name]
        if not role then
            print("LANE_WRONG_PICK "..tostring(id).." "..name)
            finished = true
            return
        end
        if role==2 then lane=LANE_MID
        elseif (role==1 or role==5)==(team==TEAM_RADIANT) then lane=LANE_BOT
        else lane=LANE_TOP end
        w = CONFIG.weights[team]
        rand = CONFIG.seed + id * 10007
        gate = newReaction(CONFIG.reaction,CONFIG.jitter,rand+71)
    end
    if now>=clock then
        clock = now+1
        print(string.format("BOTCLOCK %d %d %.3f %d",team,stage,now,id))
    end
    if CONFIG.prime or stage~=GAME_STATE_GAME_IN_PROGRESS then return end
    -- On cold shared storage, models can finish loading long after the horn.
    -- Hold all heroes until all ten have spawned. Count only this fixed window.
    if not start then
        for player=0,9 do
            if not IsHeroAlive(player) then return end
        end
        start,baseHits=now,bot:GetLastHits()
        print(string.format("LANE_START %d %d %s %.3f %d",id,team,name,start,baseHits))
    end
    local elapsed=now-start
    if elapsed>=CONFIG.stop then
        print(string.format("LANE_END %d %d %s %.3f %d",id,team,name,elapsed,bot:GetLastHits()-baseHits))
        finished=true
        return
    end
    if gate:pending() then
        local event=gate:poll(now,bot)
        if event then
            print(string.format("LANE_DELAY %d %s %d %.4f %d",id,event.kind,event.ms,event.age,event.ok and 1 or 0))
            if event.ok and event.kind=='attack' then lastAttack=now end
            tick=now
        end
        return
    end
    if elapsed+(CONFIG.reaction+CONFIG.jitter)/1000+0.1>=CONFIG.stop then return end
    if not bot:IsAlive() or bot:IsStunned() or bot:IsHexed() or bot:IsChanneling() then return end
    if now-lastAttack < bot:GetSecondsPerAttack() then return end
    local range=math.max(100,bot:GetAttackRange())
    local creeps=bot:GetNearbyLaneCreeps(1300,true)
    local target, lowest, far, nearest = nil, 1e6, nil, 1e6
    for _,c in pairs(creeps) do
        if c:IsAlive() and c:CanBeSeen() and not c:IsInvulnerable() then
            local d=GetUnitToUnitDistance(bot,c)
            if d<nearest then nearest=d; far=c end
            if d<=range+80 and c:GetHealth()<lowest then
                target, lowest=c,c:GetHealth()
            end
        end
    end
    if not target then
        prev=nil
        gate:plan(now,'move',nil,far and far:GetLocation() or GetLaneFrontLocation(team,lane,0))
        return
    end
    local dmg=math.max(1,target:GetActualIncomingDamage(bot:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL))
    local loss=0
    if prev==target and now>prevTime then
        loss=math.min(2,math.max(0,prevHP-lowest)/dmg/(now-prevTime))
    end
    prev,prevHP,prevTime = target,lowest,now
    local ratio=lowest/dmg
    local dist=GetUnitToUnitDistance(bot,target)
    local travel=bot:GetAttackPoint()+math.max(0,dist-range)/300
    if range>300 then travel=travel+dist/1000 end
    local forecast=ratio-(travel+(CONFIG.reaction+.5*CONFIG.jitter)/1000)*loss
    local x={1, math.min(3,ratio)-1.5, ratio<=1 and 1 or 0, ratio<=1.6 and 1 or 0,
             math.min(3,math.max(0,forecast))-1.5, loss, range>300 and 1 or 0,
             math.min(1,travel), role>3 and 1 or 0}
    local z=0
    for i,v in ipairs(x) do z=z+w[i]*v end
    local p=1/(1+math.exp(-math.max(-12,math.min(12,z))))
    local a=choose(p)
    if not gate:plan(now,a==1 and 'attack' or 'wait',target) then return end
    print(string.format("LANE_STEP %d %d %s %.3f %d %d %.8f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f",
        id,team,name,elapsed,bot:GetLastHits()-baseHits,a,p,x[1],x[2],x[3],x[4],x[5],x[6],x[7],x[8],x[9]))
end
