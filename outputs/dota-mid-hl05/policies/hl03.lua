-- A new VM per hero. Only uses visible units, a frozen table and its own past observations.
local memo,serial={},0
local hold,walkAt,castAt=-1,-1,-1
local stampSeen=-1
local recover=false
local lastMode=0
local function decide(mode,bot,name,id,t,home,goal,gap)
    if not bot:IsAlive() or gap then memo={};hold=-1;walkAt=-1;castAt=-1;recover=false end
    if not ready(bot) or not goal then return end
    local loc=bot:GetLocation()
    local range,damage,ms=bot:GetAttackRange(),bot:GetAttackDamage(),max(100,bot:GetCurrentMovementSpeed())
    local ranged=range>350
    local point,period=bot:GetAttackPoint(),bot:GetSecondsPerAttack()
    local proj=bot:GetAttackProjectileSpeed()
    if proj<=0 then proj=1250 end
    local modeId=ranged and 1 or 2
    if lastMode~=modeId then
        print(fmt('CS_MODE %d %.4f %d %.1f %.1f %.3f %.1f',id,t,modeId,range,damage,point,proj))
        lastMode=modeId
    end
    local SCORES=MATRIX and (MATRIX[name] or MATRIX.default)
    local now=GameTime()
    local stamp=bot:GetLastAttackTime()
    local cd=stamp>0 and max(0,stamp+period-now-point) or 0
    local step=math.floor(t*7.5+.5)
    local function stampUnit(u)
        if not memo[u] then serial=serial+1;memo[u]={uid=serial,hist={},t=t} end
        return memo[u]
    end
    if stamp>0 and stamp~=stampSeen then
        local target=bot:GetAttackTarget()
        local flight=ranged and (visible(target) and dist(loc,target:GetLocation()) or range)/proj or 0
        print(fmt('CS_F %d %d %d %.3f %.4f',id,step,(target and memo[target] and memo[target].uid) or 0,now-stamp,flight))
    end
    stampSeen=stamp
    local enemy=bot:GetNearbyLaneCreeps(1300,true)
    local own=bot:GetNearbyLaneCreeps(1300,false)
    local foe=bot:GetNearbyHeroes(1300,true,BOT_MODE_NONE)[1]
    local tower=bot:GetNearbyTowers(1200,true)[1]
    local hp=bot:GetHealth()/max(1,bot:GetMaxHealth())
    local fd=visible(foe) and dist(loc,foe:GetLocation()) or 9999
    local function duelSpell()
        if name=='nevermore' and (fd<70 or not bot:IsFacingLocation(foe:GetLocation(),36)) then return end
        return spell(bot,name,{u=foe,d=fd})
    end
    local function unsafe(p)
        return visible(tower) and dist(p,tower:GetLocation())<820
    end
    local function behind(p,s)
        local k=s/max(1,dist(p,home))
        return Vector(p.x+k*(home.x-p.x),p.y+k*(home.y-p.y),p.z)
    end
    local function walk(p)
        if t<walkAt then return end
        walkAt=t+.28
        return 3,{walk=true,goal=Vector(p.x,p.y,p.z)}
    end
    local function hit(u,kind)
        local p=u:GetLocation()
        local d=dist(loc,p)
        if kind==5 then stampUnit(u).attempt=t end
        hold=t+point+.24+min(.43,max(0,d-range)/ms)
        print(fmt('CS_Q %d %d %d %d %.0f %.0f',id,step,kind,stampUnit(u).uid,u:GetHealth(),d))
        return kind,{once=true,u=u,goal=Vector(p.x,p.y,p.z)}
    end
    if step%8==0 then
        print(fmt('CS_L %d %d %.3f %d %d %.0f %.0f %.0f %d',id,step,hp,#enemy,#own,fd,loc.x,loc.y,bit(unsafe(loc))))
    end
    for u,m in pairs(memo) do if t-m.t>1.8 then memo[u]=nil end end
    local function forecast(u,sources,eta)
        local loss=0
        for _,source in ipairs(sources) do
            if visible(source) and source:GetAttackTarget()==u then
                local r=source:GetAttackRange()
                local d=dist(source:GetLocation(),u:GetLocation())
                local f=r>320 and d/max(1,source:GetAttackProjectileSpeed()) or 0
                local period0=source:GetSecondsPerAttack()
                local delay=source:GetLastAttackTime()+period0-now
                if delay<-.055 then delay=source:GetAttackPoint()+max(0,d-r)/325 end
                if d<r+130 and period0>.3 then
                    local loss0=u:GetActualIncomingDamage(source:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)
                    if delay+f<=eta then loss=loss+loss0 end
                    if delay+period0+f<=eta then loss=loss+loss0 end
                end
            end
        end
        for _,q in ipairs(u:GetIncomingTrackingProjectiles()) do
            local caster=q.caster
            if q.is_attack and caster~=bot and visible(caster) and dist(q.location,u:GetLocation())/max(1,caster:GetAttackProjectileSpeed())<=eta then
                loss=loss+u:GetActualIncomingDamage(caster:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)
            end
        end
        return loss
    end
    local score,best,kind=-999,nil,0
    local soon,stand,focus=1e4,nil,nil
    local function consider(u,k)
        if not visible(u) or u:IsInvulnerable() then return end
        local m=stampUnit(u)
        local hist,p,h=m.hist,u:GetLocation(),u:GetHealth()
        m.t=t
        hist[#hist+1]={t,h}
        while #hist>1 and t-hist[1][1]>1.08 do table.remove(hist,1) end
        if k==6 and h*2>=u:GetMaxHealth() then return end
        local slope=min(150,max(0,hist[1][2]-h)/max(.68,t-hist[1][1]))
        local d=dist(loc,p)
        local extra=max(0,d-range)
        local eta=max(8/30+extra/ms+.07,cd)+point+(ranged and min(d,range)/proj or 0)
        local dmg=max(1,u:GetActualIncomingDamage(damage,DAMAGE_TYPE_PHYSICAL))
        local predicted=forecast(u,k==5 and own or enemy,eta)
        local drop=predicted*.74+eta*slope*.26
        local left=h-drop
        local z=left/dmg
        local b=max(-5,min(12,math.floor(z*4+.5)))
        local band=drop<18 and 0 or (drop<55 and 1 or 2)
        local key=(ranged and 1000 or 2000)+band*100+b+10
        local entry=SCORES and SCORES[key]
        local nowScore=entry and entry[1] or max(0,1-abs(z-.50)*1.22)
        local waitScore=entry and entry[2] or max(0,1-abs(z-drop*.267/eta/dmg-.5)*1.22)
        local value=nowScore-.62*waitScore
        local ok=t>=hold and not unsafe(loc) and cd<.35 and extra<=(ranged and 100 or 86) and not recover and hp>.155
        if k==5 then
            if h<=275 then
                print(fmt('CS_V %d %d %d %d %.1f %.1f %.2f %.1f %.1f %d %d %.3f %.3f',id,step,m.uid,h,dmg,extra,eta,predicted,slope,key,bit(ok),nowScore,waitScore))
            end
            local untilHit=(left-dmg)/max(13,slope,drop/eta)
            if untilHit<soon and d<1170 then
                soon=untilHit;stand=behind(p,ranged and max(310,range-94) or min(range-10,160));focus=u
            end
        end
        if not ok or (extra>0 and unsafe(p)) then return end
        local threshold=1.02
        if EXPLORE and k==5 then threshold=threshold+((CONFIG.seed+m.uid*31+id*47)%9-4)*.052 end
        local take=z<=threshold and z>-.45
        if entry and k==5 then
            take=nowScore>.34 and value>-.015 and z<1.35 and z>-.6
            if EXPLORE and (CONFIG.seed+m.uid)%9==0 then take=z<=threshold and z>-.45 end
        end
        if h<=dmg*.985 and extra<80 then take=true end
        if m.attempt and t-m.attempt<1.08 then return end
        if not take or h>dmg+125 or (k==6 and soon<1.0) then return end
        local rank=(k==5 and 3 or 0)+value+nowScore*.55-extra/480
        if rank>score then score=rank;best=u;kind=k end
    end
    for _,u in ipairs(enemy) do consider(u,5) end
    for _,u in ipairs(own) do consider(u,6) end
    if t<hold then return end
    if hp<.155 then recover=true end
    if hp>.76 then recover=false end
    if recover or unsafe(loc) then return walk(home) end
    if name=='dragon_knight' and not ranged and castAt<t and not best and (fd<920 or #enemy>=2) then
        local ult=bot:GetAbilityByName('dragon_knight_elder_dragon_form')
        if exists(ult) and ult:GetLevel()>0 and ult:IsFullyCastable() and not bot:IsSilenced() then
            hold=t+.55;castAt=t+1.0
            return 9,{ability=ult,mode='self'}
        end
    end
    if ranged and fd<440 and hp<.57 and castAt<t then
        local a,style=duelSpell()
        if a then
            hold=t+.3;castAt=t+1
            return 9,{u=foe,goal=foe:GetLocation(),ability=a,mode=style}
        end
    end
    -- Keep the melee hero in experience range while avoiding exposed trades.
    if not ranged and fd<=404 and castAt<t and not foe:IsInvulnerable() and (not best or hp<.46) then
        local a,style=duelSpell()
        if a then
            hold=t+.31;castAt=t+1
            return 9,{u=foe,goal=foe:GetLocation(),ability=a,mode=style}
        end
    end
    if hp<.30 and fd<520 and not best then return walk(behind(loc,235)) end
    if best then return hit(best,kind) end
    if fd<1250 and not foe:IsInvulnerable() then
        if fd<(ranged and range-10 or 395) and castAt<t then
            local a,style=duelSpell()
            if a and soon>.42 then
                hold=t+.35;castAt=t+1
                return 9,{u=foe,goal=foe:GetLocation(),ability=a,mode=style}
            end
        end
        if cd<.31 and fd<=range+16 and soon>1.52 then return hit(foe,7) end
        if ranged and fd<max(300,range-145) then return walk(behind(loc,325)) end
        if hp<.42 and fd<455 and #own<2 then return walk(home) end
    end
    if not focus then
        if visible(tower) or (fd<1100 and #own==0) then return walk(behind(loc,320)) end
        return walk(goal)
    end
    if not ranged and soon>1.05 and fd<850 then stand=behind(focus:GetLocation(),415) end
    if unsafe(stand) then return walk(behind(loc,150)) end
    if dist(loc,stand)>(ranged and 90 or 75) then return walk(stand) end
end
