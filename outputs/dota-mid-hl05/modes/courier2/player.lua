-- Mamba-1 temporal block following a four-head spatial Transformer.
-- One closure per player. No history, outcome signal or device shared between bot VMs.
local function newHybrid(W)
    local sqrt,exp,log,max=math.sqrt,math.exp,math.log,math.max
    local function silu(a) return a/(1+exp(-a)) end
    local function dot(a,b)
        local s=0
        for k=1,#a do s=s+a[k]*b[k] end
        return s
    end
    local function linear(name,x,activate)
        local w,b=W[name..'.weight'],W[name..'.bias']
        local out={}
        for i=1,#w do
            local r=dot(w[i],x)+(b and b[i] or 0)
            out[i]=activate and silu(r) or r
        end
        return out
    end
    local function norm(name,x)
        local w,b=W[name..'.weight'],W[name..'.bias']
        local mean,var=0,0
        for i=1,24 do mean=mean+x[i] end
        mean=mean/24
        for i=1,24 do var=var+(x[i]-mean)*(x[i]-mean) end
        local scale=1/sqrt(var/24+.00001)
        local y={}
        for i=1,24 do y[i]=b[i]+w[i]*(x[i]-mean)*scale end
        return y
    end
    local function add(x,y)
        for i=1,24 do x[i]=x[i]+y[i] end
        return x
    end
    local function spatial(obs)
        local kv,q={},nil
        for j,x in ipairs(obs) do
            local z=norm('spatial.pre',x)
            if j==1 then q=linear('spatial.query',z) end
            kv[j]=linear('spatial.kv',z)
        end
        local out={}
        for head=0,3 do
            local base=head*6
            local high,weights=-1e30,{}
            for j,k in ipairs(kv) do
                local ds=0
                for i=base+1,base+6 do ds=ds+q[i]*k[i] end
                weights[j]=ds/sqrt(6)
                high=max(high,weights[j])
            end
            local total=0
            for j=1,#weights do
                weights[j]=exp(weights[j]-high)
                total=total+weights[j]
            end
            for i=base+1,base+6 do
                local a=0
                for j,k in ipairs(kv) do a=a+weights[j]*k[24+i] end
                out[i]=a/total
            end
        end
        local h=add(linear('spatial.out',out),obs[1])
        local temp=linear('spatial.expand',norm('spatial.norm',h),true)
        return add(h,linear('spatial.contract',temp))
    end
    local history={}
    local state={}
    local function remember(h,reset)
        if reset then history={};state={} end
        local x=linear('memory.ingate',norm('memory.pre',h))
        local f=W['memory.convolution.weight']
        local bias=W['memory.convolution.bias']
        local u={}
        for i=1,24 do
            local a=bias[i]+f[i][4]*x[i]
            for s=1,#history do a=a+history[s][i]*f[i][4-s] end
            u[i]=silu(a)
        end
        history[3]=history[2];history[2]=history[1];history[1]=x
        local abc=linear('memory.bc',u)
        local steps=linear('memory.dt',{abc[1],abc[2]})
        local rates,skip=W['memory.A'],W['memory.skip']
        local y={}
        for j=1,24 do
            local d=steps[j]
            if d<20 then d=log(1+exp(d)) end
            local s=state[j] or {}
            local z=skip[j]*u[j]
            for n=1,6 do
                s[n]=exp(-d*rates[j][n])*(s[n] or 0)+u[j]*d*abc[n+2]
                z=z+abc[n+8]*s[n]
            end
            state[j]=s
            y[j]=silu(x[j+24])*z
        end
        return add(linear('memory.out',y),h)
    end
    return function(kinds,values,hero,reset)
        local obs,counts={},{}
        for i,k in ipairs(kinds) do
            obs[i]=add(linear('obs',values[i]),W['kind.weight'][k+1])
            counts[k]=(counts[k] or 0)+1
        end
        add(obs[1],W['hero.weight'][hero+1])
        local h=norm('final',remember(spatial(obs),reset))
        local cmd=linear('command',h)
        local q=linear('query',h)
        local scores={}
        for i,k in ipairs(kinds) do
            if k==0 or k>=10 then scores[i]=-10000
            else
                scores[i]=cmd[k+1]+dot(q,linear('key',obs[i]))/sqrt(24)-log(counts[k])
            end
        end
        return scores,linear('value',h)[1]
    end
end

local function newDraw(seed)
    local x=seed
    return function(scores)
        x=(x*16807)%2147483647
        local high,total=-1e30,0
        for i=1,#scores do high=math.max(high,scores[i]) end
        for i=1,#scores do total=total+math.exp(scores[i]-high) end
        local cut=x/2147483647*total
        local chosen=nil
        for i,k in ipairs(scores) do
            if k>-9999 then
                cut=cut-math.exp(k-high)
                chosen=i
                if cut<=0 then break end
            end
        end
        return chosen,scores[chosen]-high-math.log(total)
    end
end

-- These self-only measurements are written for the learner. No other actor
-- can read this stream or obtain an opponent's unobserved values from it.
local fmt,abs,max,min,sqrt=string.format,math.abs,math.max,math.min,math.sqrt
local function bit(v) if v then return 1 else return 0 end end
local function exists(u) return u and not (u.IsNull and u:IsNull()) end
local function visible(u) return exists(u) and u:CanBeSeen() and u:IsAlive() end
local function ready(b)
    return b:IsAlive() and not b:IsStunned() and not b:IsHexed() and not b:IsChanneling()
        and not (b.IsUsingAbility and b:IsUsingAbility())
end
local function dist(a,b)
    return sqrt((a.x-b.x)^2+(a.y-b.y)^2)
end
local function observeBuildings(team,sec,t)
    local data={}
    local function put(u)
        if not exists(u) or not u:IsAlive() then data[#data+1]='0'
        else data[#data+1]=tostring(math.floor(min(1.,u:GetHealth()/max(1,u:GetMaxHealth()))*100000+.5)) end
    end
    if GetAncient then put(GetAncient(team)) else data[1]='-1' end
    for i=0,10 do
        if GetTower then put(GetTower(team,i)) else data[#data+1]='-1' end
    end
    for i=0,5 do
        if GetBarracks then put(GetBarracks(team,i)) else data[#data+1]='-1' end
    end
    print(fmt("A_BASE %d %d %.6f %s",team,sec,t,table.concat(data,' ')))
end
local function status(bot,id,sec,t)
    local xp=bot.GetXPNeededToLevel and bot:GetXPNeededToLevel() or -1
    local gold=bot.GetGold and bot:GetGold() or -1
    local worth=bot.GetNetWorth and bot:GetNetWorth() or -1
    local killed=GetHeroKills and GetHeroKills(id) or -1
    local died=GetHeroDeaths and GetHeroDeaths(id) or -1
    print(fmt('A_STATUS %d %d %.6f %d %d %d %.3f %.3f %d %d %d %d %d %d %d %d',
        id,sec,t,bit(bot:IsAlive()),bot:GetHealth(),bot:GetMaxHealth(),bot:GetMana(),bot:GetMaxMana(),
        bot:GetLevel(),xp,gold,worth,bot:GetLastHits(),bot:GetDenies(),killed,died))
end
-- Fixed opening build and automatic ability leveling, all requests delayed.
-- Purchases only at the own fountain with current gold. No free items.
local opening={'item_boots','item_gloves','item_blades_of_attack','item_belt_of_strength','item_chainmail','item_claymore'}
local function stockcheck()
    local nextStamp=0
    return function(bot,id,t)
        if t<nextStamp then return end
        nextStamp=nextStamp+2
        local observed={}
        for i=0,14 do
            local u=bot:GetItemInSlot(i)
            if exists(u) then observed[#observed+1]=i..'='..u:GetName()..'/'..u:GetCurrentCharges() end
        end
        local nc=GetNumCouriers and GetNumCouriers() or -1
        local c=nc>0 and GetCourier(0) or nil
        print(fmt('V5_GOODS %d %.4f %d %d %d %d %d %s',id,t,bot:GetGold(),bot:GetLastHits(),nc,
            exists(c) and GetCourierState(c) or -1,bot:GetStashValue(),table.concat(observed,',')))
        if t>117 and t<128 and GetRuneStatus then
            for _,j in ipairs({RUNE_POWERUP_1,RUNE_POWERUP_2}) do
                print(fmt('V5_RIVER %d %.4f %d %s %s %s',id,t,j,tostring(GetRuneStatus(j)),
                    tostring(RUNE_STATUS_AVAILABLE),tostring(RUNE_STATUS_MISSING)))
            end
        end
    end
end


-- Optional secondary-rules shop. Never has access to AddItem or external funds.
-- All purchases and courier requests use the hero's bot VM, including DK.
local function delivery()
    local action,nextStep,idx,shipAt=nil,5,1,0
    return function(bot,id,t)
        local cfg=PROFILE[id]
        if not cfg or not cfg.delivery or not bot.GetItemInSlot or t<5 then return end
        if not bot:IsAlive() then action=nil;return end
        if action then
            if t-action.sent<8/30-.00012 then return end
            local a=action;action=nil
            if t-a.sent>.62 then return end
            if a.kind=='buy' then
                local before=bot:GetGold()
                if before>=a.cost and a.cost>0 and GetItemCost(a.name)==a.cost then
                    local status=bot:ActionImmediate_PurchaseItem(a.name)
                    local after=bot:GetGold()
                    local ok=before-after==a.cost
                    if ok then idx=idx+1;nextStep=t+.2 else nextStep=t+6 end
                    print(fmt('A_BUILD %d %.6f %.6f %d %s %d %d %d',id,a.sent,t,bit(ok),a.name,a.cost,before,after))
                    print(fmt('V5_DELIVERY %d %.6f %d %s %d %s',id,t,idx,a.name,bot:GetStashValue(),tostring(status)))
                end
            elseif a.kind=='call' and exists(a.unit) and bot:GetStashValue()>0 and a.unit:IsAlive() then
                local ok=bot:ActionImmediate_Courier(a.unit,a.order)
                shipAt=t+(ok and 13 or 2)
                print(fmt('V5_SHIP %d %.6f %.6f %d %s %d',id,a.sent,t,a.order,tostring(ok),bot:GetStashValue()))
            end
            return
        end
        if t<nextStep or math.floor(t*30+.5)%4~=0 then return end
        nextStep=t+.4
        if not GetNumCouriers or GetNumCouriers()~=1 or not GetCourier or not bot.ActionImmediate_Courier then return end
        local courier=GetCourier(0)
        if not exists(courier) or not courier:IsAlive() then return end
        if t>shipAt and bot:GetStashValue()>0 and COURIER_ACTION_TAKE_AND_TRANSFER_ITEMS then
            action={kind='call',unit=courier,sent=t,order=COURIER_ACTION_TAKE_AND_TRANSFER_ITEMS}
            return
        end
        local name=cfg.delivery[idx]
        if name and GetItemCost and bot:GetStashValue()==0 then
            local cost=GetItemCost(name)
            if cost and cost>0 and bot:GetGold()>=cost then
                action={kind='buy',cost=cost,name=name,sent=t}
            end
        end
    end
end


local function admin()
    local freight,check=delivery(),stockcheck()
    local q=nil
    local nextCheck=-1
    local which=1
    local function permitted(bot,a)
        return exists(a) and a:GetName() and not a:IsHidden() and bot:GetAbilityPoints()>0 and a:CanAbilityBeUpgraded()
    end
    return function(bot,id,t,home)
        check(bot,id,t)
        freight(bot,id,t)
        if q then
            if t-q.t<8/30-.00012 then return end
            local item=q
            q=nil
            local ok=bot:IsAlive() and t-item.t<.66
            local before=bot:GetGold()
            if item.buy then
                ok=ok and before>=item.cost and dist(home,bot:GetLocation())<750.
                if ok then
                    bot:ActionImmediate_PurchaseItem(item.name)
                    which=which+1
                end
            else
                ok=ok and permitted(bot,item.ability) and item.ability:GetName()==item.name
                if ok then bot:ActionImmediate_LevelAbility(item.name) end
            end
            print(fmt('A_BUILD %d %.6f %.6f %d %s %d %d %d',id,item.t,t,bit(ok),item.name,item.cost or 0,before,bot:GetGold()))
            return
        end
        if t<nextCheck or not bot:IsAlive() then return end
        nextCheck=t+.6
        if which<=#opening and GetItemCost and bot.ActionImmediate_PurchaseItem and dist(home,bot:GetLocation())<750. then
            local name=opening[which]
            local cost=GetItemCost(name)
            if cost and cost>0 and bot:GetGold()>=cost then q={t=t,buy=true,cost=cost,name=name};return end
        end
        if bot:GetAbilityPoints()>0 and bot.GetAbilityInSlot and bot.ActionImmediate_LevelAbility then
            local heroName=string.gsub(bot:GetUnitName(),'^npc_dota_hero_', '')
            local pref=CONFIG.casts[heroName]
            local ability=pref and bot:GetAbilityByName(pref[1])
            if permitted(bot,ability) then
                q={t=t,name=ability:GetName(),ability=ability};return
            end
            for _,slot in ipairs({5,0,1,2,3,4}) do
                local a=bot:GetAbilityInSlot(slot)
                if permitted(bot,a) then
                    local key=a:GetName()
                    if not string.find(key,'special_bonus',1,true) and string.match(key,'^[%w_]+$') then
                        q={t=t,name=key,ability=a};return
                    end
                end
            end
        end
    end
end

-- Candidate tokens are derived before inference. A delayed command can be
-- vetoed later, but never retargeted. Coordinates use own-base orientation.
local hex={}
for i=0,255 do hex[i]=fmt('%02x',i) end
local function quant(v)
    return max(-127,min(127,math.floor(v*127+.5)))
end
local function row()
    return {0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0}
end
local function spell(bot,name,enemy)
    local cap=CONFIG.casts[name]
    if not cap or not enemy or enemy.d>cap[3] or not bot.GetAbilityByName then return end
    local a=bot:GetAbilityByName(cap[1])
    if not exists(a) or a:IsHidden() or a:GetLevel()<1 or not a:IsFullyCastable() or bot:IsSilenced() then return end
    return a,cap[2]
end
local function candidates(bot,role,side,id)
    local sign=side==TEAM_RADIANT and 1 or -1
    local home=bot:GetLocation()
    home=Vector(home.x,home.y,home.z)
    local safe=side==TEAM_RADIANT and LANE_BOT or LANE_TOP
    local off=side==TEAM_RADIANT and LANE_TOP or LANE_BOT
    local route=(role==2 and LANE_MID or ((role==1 or role==5) and safe or off))
    local alt=(route==LANE_MID and safe or LANE_MID)
    -- Sample immutable geometry, never the engine's true creep frontier.
    local function trace(lane)
        local a={}
        for i=0,20 do
            -- The native amount is already relative to the caller's team.
            local p=GetLocationAlongLane(lane,i/20)
            a[i]=Vector(p.x,p.y,p.z)
        end
        assert(sign*(a[0].x+a[0].y)<-8000 and sign*(a[20].x+a[20].y)>8000,
               'Invalid own-base to enemy-base lane geometry')
        print(fmt('A_PATH %d %d %.1f %.1f %.1f %.1f %.1f %.1f',id,lane,
              a[0].x,a[0].y,a[10].x,a[10].y,a[20].x,a[20].y))
        return a
    end
    local track,other=trace(route),trace(alt)
    local function along(origin,line)
        local index,best=0,1e9
        for i=0,20 do
            local d=dist(origin,line[i])
            if d<best then index=i;best=d end
        end
        return line[min(20,index+3)],index/20
    end
    local function near(origin,units)
        local a={}
        for _,u in pairs(units) do
            if visible(u) and u~=bot and not (u.IsIllusion and u:IsIllusion()) then
                local p=u:GetLocation()
                local d=dist(origin,p)
                if d<=1300 then a[#a+1]={u=u,pos=Vector(p.x,p.y,p.z),d=d} end
            end
        end
        table.sort(a,function(x,y)return x.d<y.d end)
        return a
    end
    local previous=nil
    return home,function(name,t,reset,feedback)
        local p=bot:GetLocation()
        local hero=row()
        local kinds,values,moves,payload={},{},{},{}
        local function add(k,v,move)
            local code={hex[k]}
            for j=1,24 do
                local c=quant(v[j])
                code[j+1]=hex[c+127]
                v[j]=c/127
            end
            local idx=#kinds+1
            kinds[idx]=k;values[idx]=v;moves[idx]=move
            payload[idx]=table.concat(code)
        end
        local goal,progress=along(p,track)
        local middle=along(p,other)
        local active=ready(bot)
        local e,c,f,d,b={},{},{},{},{}
        if active then
            e=near(p,bot:GetNearbyHeroes(1300,true,BOT_MODE_NONE))
            c=near(p,bot:GetNearbyLaneCreeps(1300,true))
            f=near(p,bot:GetNearbyHeroes(1300,false,BOT_MODE_NONE))
            d=near(p,bot:GetNearbyLaneCreeps(1300,false))
            if GetUnitList and UNIT_LIST_ENEMY_BUILDINGS then
                b=near(p,GetUnitList(UNIT_LIST_ENEMY_BUILDINGS))
            else
                b=near(p,bot:GetNearbyTowers(1300,true))
                if bot.GetNearbyBarracks then
                    for _,z in ipairs(near(p,bot:GetNearbyBarracks(1300,true))) do b[#b+1]=z end
                end
                if GetAncient then
                    for _,z in ipairs(near(p,{GetAncient(5-side)})) do b[#b+1]=z end
                end
            end
        end
        local hp=bot:GetHealth()/max(1,bot:GetMaxHealth())
        local mana=bot:GetMana()/max(1,bot:GetMaxMana())
        hero[1]=sign*p.x/8500;hero[2]=sign*p.y/8500;hero[3]=dist(home,p)/16000
        hero[4]=hp;hero[5]=mana;hero[6]=bot:GetLevel()/30
        hero[7]=bot:GetAttackRange()/900;hero[8]=bot:GetAttackDamage()/350
        hero[9]=(not reset and previous and previous-hp) or 0
        hero[10]=(bot.GetCurrentMovementSpeed and bot:GetCurrentMovementSpeed() or 0)/600
        hero[10+role]=1
        hero[16]=progress;hero[17]=bot:GetGold()/10000
        hero[18]=t/3600;hero[19]=sign
        hero[20]=#f/4;hero[21]=#e/5;hero[22]=#d/8;hero[23]=#c/8
        hero[24]=bit(active)
        previous=hp
        add(0,hero)
        add(1,feedback,{})
        if active then
            local function vector(point)
                local r=row()
                r[1]=sign*(point.x-p.x)/1800;r[2]=sign*(point.y-p.y)/1800
                r[3]=dist(p,point)/1800
                return r
            end
            local function unit(k,z,ability,mode)
                local r=vector(z.pos);local u=z.u
                local h=u:GetHealth()
                r[4]=h/max(1,u:GetMaxHealth())
                r[5]=h/600
                if k==7 or k==9 or k==10 then
                    r[6]=u:GetLevel()/30;r[7]=u:GetAttackRange()/900
                    r[9]=u:GetMana()/max(1,u:GetMaxMana())
                end
                r[8]=h/max(1,bot:GetAttackDamage()*4)
                r[10]=(z.d-bot:GetAttackRange())/1300
                r[16]=bit(k==8 and string.find(u:GetUnitName(),'fort',1,true))
                add(k,r,{u=u,goal=z.pos,ability=ability,mode=mode})
            end
            add(2,vector(goal),{goal=goal})
            -- No side-lane waypoint in mid-only.
            if dist(home,p)>1200 then add(4,vector(home),{goal=home}) end
            local function targets(k,group,limit)
                local n=0
                for _,z in ipairs(group) do
                    local u=z.u
                    if k==10 or (not u:IsInvulnerable() and (k~=6 or u:GetHealth()*2<u:GetMaxHealth())) then
                        unit(k,z);n=n+1
                        if n>=limit then break end
                    end
                end
            end
            targets(5,c,3);targets(6,d,1);targets(7,e,2);targets(8,b,2)
            local a,mode=spell(bot,name,e[1])
            if a and not e[1].u:IsInvulnerable() then unit(9,e[1],a,mode) end
            targets(10,f,2)
        end
        return kinds,values,moves,payload
    end
end
local function execute(bot,id,t,q,previous)
    local kind=q.kind
    local a=q.request
    local valid=not q.expired and ready(bot) and t-q.time<.8
    if a.u then
        valid=valid and visible(a.u) and not a.u:IsInvulnerable() and
              dist(a.goal,a.u:GetLocation())<=480 and dist(bot:GetLocation(),a.u:GetLocation())<=1500
        if kind==6 then valid=valid and a.u:GetHealth()*2<a.u:GetMaxHealth() end
    end
    if valid and kind==9 then
        valid=exists(a.ability) and not a.ability:IsHidden() and a.ability:IsFullyCastable() and not bot:IsSilenced()
    end
    local duplicate=false
    if valid and previous and previous.kind==kind then
        if kind>=5 and kind<=8 then
            duplicate=previous.request.u==a.u and bot.GetAttackTarget and bot:GetAttackTarget()==a.u or false
        elseif kind>=2 and kind<=4 then
            duplicate=t-previous.executed<.8 and dist(previous.request.goal,a.goal)<1.
        end
    end
    local stamp=bot.GetLastAttackTime and bot:GetLastAttackTime() or -1
    if valid and not duplicate and a.rune~=nil then
        bot:Action_PickUpRune(a.rune)
    elseif valid and not duplicate then
        if kind==2 or kind==3 then bot:Action_AttackMove(a.goal)
        elseif kind==4 then bot:Action_MoveToLocation(a.goal)
        elseif kind==9 then
            if a.mode=='point' then bot:Action_UseAbilityOnLocation(a.ability,a.goal)
            elseif a.mode=='entity' then bot:Action_UseAbilityOnEntity(a.ability,a.u)
            else bot:Action_UseAbility(a.ability) end
        else bot:Action_AttackUnit(a.u,false) end
    end
    local issued=valid and not duplicate
    print(fmt('A_GO %d %d %.6f %.5f %d %d %d %.6f',id,q.sec,t,1000*(t-q.time),kind,bit(issued),bit(duplicate),stamp))
    if issued then q.executed=t;return q end
    return previous
end

-- Both mid bots run the same code with independent recurrent state and random stream.
local name,home,feature,net,random,build,role,team,id,hero=nil,nil,nil,nil,nil,nil,nil,nil,nil,nil
local base=nil
local over=false
local nextClock=-1000
local lastPhase=nil
local queue={}
local previous,lastPosition,lastGrid=nil,nil,nil
local occupied=0
local prevAlive=nil
local sec=-1
local function endGame(bot,now,state)
    local winner=-1
    if GetGameWinner then winner=GetGameWinner() or -1 end
    if role==2 then observeBuildings(team,sec+1,now) end
    print(fmt('A_FINISH %d %d %.6f %d %d',id,team,now,state,winner))
end
function Think()
    local bot=GetBot()
    if not bot or over then return end
    local now,phase=DotaTime(),GetGameState()
    if not name then
        name=string.gsub(bot:GetUnitName(),'^npc_dota_hero_', '')
        role=CONFIG.roles[name];hero=CONFIG.heroes[name]
        id=bot:GetPlayerID();team=GetTeam()
        if not role or not hero then
            over=true
            print(fmt('LANE_WRONG_PICK %d %s',id,name))
            return
        end
        build=admin()
        net=newHybrid(team==2 and HOME_MODEL or AWAY_MODEL)
        random=newDraw(CONFIG.seed+(hero+1)*6779)
        print(fmt('A_HERO %d %d %s %d %d %s',id,team,name,role,hero,CONFIG.policy[team]))
    end
    if now>=nextClock or phase~=lastPhase then
        print(fmt("BOTCLOCK %d %d %.4f %d",team,phase,now,id))
        nextClock=now+.98;lastPhase=phase
    end
    if CONFIG.prime then return end
    if phase==GAME_STATE_POST_GAME or phase==6 then
        endGame(bot,now,phase)
        over=true;return
    end
    if phase~=GAME_STATE_GAME_IN_PROGRESS then return end
    if not base then
        local a,b=GetTeamPlayers(2),GetTeamPlayers(3)
        print(fmt('MID_COUNT %d %d %d %d %d',team,#a,#b,a[1] or -1,b[1] or -1))
        if #a~=1 or #b~=1 then print('MID_REJECT wrong players');over=true;return end
        if not IsHeroAlive(a[1]) or not IsHeroAlive(b[1]) then return end
        base=now
        home,feature=candidates(bot,role,team,id)
        print(fmt('A_START %d %.7f',id,now))
    end
    local t=now-base
    if not bot:IsAlive() then
        prevAlive=false
        for _,q in ipairs(queue) do q.expired=true end
        previous=nil
    end
    if t>=CONFIG.horizon then
        print(fmt('A_LIMIT %d %.6f',id,t))
        print(fmt('LANE_END %d %d %s %.3f %d',id,team,name,t,bot:GetLastHits()))
        over=true;return
    end
    local tick=math.floor(t*30+.5)
    if lastGrid and tick-lastGrid>4 then
        for _,q in ipairs(queue) do q.expired=true end
        previous=nil
    end
    while #queue>0 and tick-queue[1].tick>=8 and t-queue[1].time>=8/30-.00012 do
        local q=table.remove(queue,1)
        if tick-q.tick>11 then q.expired=true end
        previous=execute(bot,id,t,q,previous)
    end
    build(bot,id,t,home)
    if tick%4~=0 or (lastGrid and tick<=lastGrid) then return end
    sec=sec+1
    local alive=bot:IsAlive()
    local gap=lastGrid and tick-lastGrid>4
    local reset=occupied==0 or occupied>=64 or gap or (not prevAlive and alive)
    if reset then occupied=0 end
    lastGrid=tick
    prevAlive=alive
    status(bot,id,sec,t)
    if role==2 then observeBuildings(team,sec,t) end
    local info=row()
    if previous then
        info[previous.kind]=1
        info[20]=min(1,(t-previous.executed)/4)
    end
    for _,q in ipairs(queue) do
        if not q.expired then info[9+q.kind]=1 end
    end
    info[19]=#queue/2
    local point=bot:GetLocation()
    local sign=team==2 and 1 or -1
    if lastPosition and not reset then
        info[21]=sign*(point.x-lastPosition.x)/90
        info[22]=sign*(point.y-lastPosition.y)/90
    end
    lastPosition=Vector(point.x,point.y,point.z)
    local target=bot.GetAttackTarget and bot:GetAttackTarget() or nil
    local stamp=bot.GetLastAttackTime and bot:GetLastAttackTime() or -1
    local ap=bot.GetAttackPoint and bot:GetAttackPoint() or -1
    info[23]=bit(exists(target))
    info[24]=ap>=0 and min(1,ap) or 0
    print(fmt('A_FEED %d %d %d %.6f %.6f %d %d %d',id,sec,tick,stamp,ap,info[23],#queue,previous and previous.kind or 0))
    local kinds,x,moves,packed=feature(name,t,reset,info)
    local scores,value=net(kinds,x,hero,reset)
    local i,lp=random(scores)
    local k=kinds[i]
    print(fmt('A_DEC %d %d %.6f %d %d %d %.10g %.10g %d',id,sec,t,bit(reset),i,k,lp,value,#kinds))
    for j=1,#packed,7 do
        print(fmt('A_SET %d %d %d %s',id,sec,j,table.concat(packed,'',j,min(j+6,#packed))))
    end
    if k~=1 then
        queue[#queue+1]={time=t,tick=tick,sec=sec,kind=k,request=moves[i]}
        assert(#queue<=3)
    end
    occupied=occupied+1
end

