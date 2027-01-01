-- Single local mid player. Tested clock starts at the horn.
local lane,home,base,id,name,build=nil,nil,nil,nil,nil,nil
local q,lastTick,previous,done,sec={},nil,nil,false,-1
local function target(loc)
    local best,d=0,1e9
    for i=0,20 do
        local r=dist(loc,lane[i])
        if r<d then d=r;best=i end
    end
    return lane[min(20,best+3)]
end
function Think()
    if done or GetGameState()~=GAME_STATE_GAME_IN_PROGRESS then return end
    local bot=GetBot()
    if not exists(bot) then return end
    if not base then
        if not bot:IsAlive() then return end
        name=string.gsub(bot:GetUnitName(),'^npc_dota_hero_', '')
        if not LINEUP[name] then done=true;return end
        local team=GetTeam()
        id=bot:GetPlayerID()
        PROFILE[id]=LINEUP[name]
        local start=bot:GetLocation()
        home=Vector(start.x,start.y,start.z)
        lane={}
        for i=0,20 do
            local mark=GetLocationAlongLane(LANE_MID,i/20)
            lane[i]=Vector(mark.x,mark.y,mark.z)
        end
        build=admin()
        base=DotaTime()
        print(fmt('A_HERO %d %d %s 2 0 hl3',id,team,name))
        print(fmt('A_START %d %.7f',id,base))
    end
    local t=DotaTime()-base
    if t>=LIMIT_SECONDS then
        print(fmt('A_LIMIT %d %.6f',id,t))
        print(fmt('LANE_END %d %d %s %.3f %d',id,GetTeam(),name,t,bot:GetLastHits()))
        done=true
        return
    end
    local tick=math.floor(t*30+.5)
    local gap=lastTick and tick-lastTick>4
    if not bot:IsAlive() or gap then
        for _,a in ipairs(q) do a.expired=true end
        previous=nil
    end
    while #q>0 and tick-q[1].tick>=8 and t-q[1].time>=8/30-.00012 do
        local a=table.remove(q,1)
        if tick-a.tick>11 then a.expired=true end
        previous=execute(bot,id,t,a,previous)
    end
    build(bot,id,t,home)
    if tick%4~=0 or (lastTick and tick<=lastTick) then return end
    lastTick=tick;sec=sec+1
    if TRACE then status(bot,id,sec,t) end
    local goal=ready(bot) and target(bot:GetLocation()) or nil
    local k,a=decide('hl3',bot,name,id,t,home,goal,gap)
    if k then
        q[#q+1]={time=t,tick=tick,sec=sec,kind=k,request=a}
        assert(#q<=3)
    end
end

