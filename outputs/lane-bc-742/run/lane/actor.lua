-- 30 Hz simulation. Inputs and actions are sampled every four ticks, queued for at least eight ticks.
local function newActor(mode)
    local predict=policyNew(policyWeights())
    local queue,step,prev,lastMove,checkpoint={},0,nil,nil,0
    local nowAt=-1000
    local random=CONFIG.seed+7421
    local protect=-1
    local max,min,sqrt,exp,log=math.max,math.min,math.sqrt,math.exp,math.log
    local function flag(v) return v and 1 or 0 end
    local function unit(x,y)
        local d=sqrt(x*x+y*y)
        return x/max(d,1),y/max(d,1),log(1+d)/9
    end
    local function issue(bot,id,now)
        while queue[1] and now-queue[1].at>=0.2666 do
            local q=table.remove(queue,1)
            local ok=bot:IsAlive() and not bot:IsStunned() and not bot:IsHexed() and not bot:IsChanneling()
            if ok and q.kind==2 then
                local c=q.creep
                ok=c and not (c.IsNull and c:IsNull()) and c:IsAlive() and c:CanBeSeen() and not c:IsInvulnerable() and not bot:IsDisarmed()
                if ok then bot:Action_AttackUnit(c,true) end
            elseif ok and q.kind==1 then
                bot:Action_MoveToLocation(q.dest)
            elseif ok and q.kind==3 then bot:Action_ClearActions(true) end
            print(string.format('N_EXEC %d %d %d %.5f %d',id,q.seq,q.kind,(now-q.at)*1000,flag(ok)))
        end
    end
    return function(bot,now,t,base)
        local id=bot:GetPlayerID()
        local hits=bot:GetLastHits()-base
        if hits~=checkpoint then
            print(string.format('N_LH %d %.4f %d',id,t,hits))
            checkpoint=hits
        end
        issue(bot,id,now)
        if now<nowAt or not bot:IsAlive() or t+0.31>=CONFIG.stop then return end
        nowAt=now+0.115
        step=step+1
        local team=GetTeam()
        local s=team==TEAM_RADIANT and 1 or -1
        local pos=bot:GetLocation()
        local rng=bot:GetAttackRange()
        local damage=max(1,bot:GetAttackDamage())
        if prev and t-prev.t>2 then prev=nil;lastMove=nil end
        local dt=prev and t-prev.t or 0
        local vx,vy=0,0
        if prev then
            vx=max(-1,min(1,s*(pos.x-prev.x)/max(10,dt*400)))
            vy=max(-1,min(1,s*(pos.y-prev.y)/max(10,dt*400)))
        end
        local px,py,lx,ly,ll,age,f=0,0,0,0,0,1,0
        if prev then px,py=unit(s*prev.dx,s*prev.dy) end
        if lastMove and t-lastMove.t<2 then
            lx,ly,ll=unit(s*(lastMove.x-pos.x),s*(lastMove.y-pos.y))
            age=(t-lastMove.t)/2;f=1
        end
        local pk=prev and prev.kind or 0
        local history,seen,cs,near,dist,inrange={}, {},{},nil,1e6,0
        local X={{1,1,rng/800,damage/100,bot:GetHealth()/max(1,bot:GetMaxHealth()),s*pos.x/8000,s*pos.y/8000,
            vx,vy,0,0,0,min(dt,2)/2,0,flag(pk==1),flag(pk==2),flag(pk==3),flag(pk==4),
            px,py,t/180,lx,ly,ll,age,f}}
        for _,c in pairs(bot:GetNearbyLaneCreeps(1300,true)) do
            if c:IsAlive() and c:CanBeSeen() and not c:IsInvulnerable() then
                local a=c:GetLocation()
                local dx,dy=s*(a.x-pos.x),s*(a.y-pos.y)
                local d=sqrt(dx*dx+dy*dy)
                if d<=1300 and #cs<15 then
                    local u,v,l=unit(dx,dy)
                    local h,m=c:GetHealth(),max(1,c:GetMaxHealth())
                    local r=h/damage
                    local past=prev and prev.hp[c]
                    local loss=min(2,max(0,(past or h)-h)/damage/max(0.02,dt))/2
                    if d<dist then near=c;dist=d end
                    if d<=rng+80 then inrange=inrange+1 end
                    history[c]=h
                    cs[#cs+1]=c
                    X[#X+1]={0,1,h/600,h/m,m/600,dx/1300,dy/1300,d/1300,u,v,l,(d-rng)/1300,flag(d<=rng+80),flag(d<=rng),
                        min(4,r)/4,flag(r<=1),flag(r<=1.6),loss,flag(past),rng/800,0,0,0,0,0,0}
                end
            end
        end
        X[1][14]=#cs/10
        local kind,which,m,logits=predict(X)
        -- Seeded sampling avoids getting permanently stuck in move or idle.
        local top=logits[kind]
        local prob,den={},0
        for j=1,4 do
            prob[j]=exp(logits[j]-top)
            den=den+prob[j]
        end
        random=(random*16807)%2147483647
        local u=random/2147483647*den
        for j=1,4 do
            u=u-prob[j]
            if u<=0 then kind=j;break end
        end
        -- A separate, assisted sensitivity test uses a fixed attack probability threshold.
        if mode=='focus' then
            if t>=protect and inrange>0 and prob[2]/den>=0.10 then kind=2;protect=t+0.65
            else kind=4 end
        end
        local choice=kind
        local guide=false
        local dest=nil
        if mode~='free' and (#cs==0 or (mode=='focus' and inrange==0)) and (mode~='focus' or t>=protect) then
            guide=true
            local v=near and near:GetLocation() or GetLaneFrontLocation(team,LANE_MID,0)
            dest=Vector(v.x,v.y,v.z)
            kind=1
        elseif kind==1 then
            local len=exp(9*max(0,min(1.15,m[3])))-1
            local norm=max(.0001,sqrt(m[1]^2+m[2]^2))
            dest=Vector(pos.x+s*m[1]*len/norm,pos.y+s*m[2]*len/norm,pos.z)
        end
        local target=cs[which]
        local dx,dy=0,0
        if dest then
            dx,dy=dest.x-pos.x,dest.y-pos.y
            lastMove={x=dest.x,y=dest.y,t=t}
        end
        print(string.format('N_PLAN %d %d %.4f %d %d %d %d %d %d %d %.1f %.1f %d %.3f %.3f %.3f %.3f',
            id,step,t,hits,#cs,inrange,choice,kind,which,flag(guide),pos.x,pos.y,target and target:GetHealth() or 0,
            logits[1],logits[2],logits[3],logits[4]))
        if kind~=4 then queue[#queue+1]={kind=kind,at=now,seq=step,dest=dest,creep=target} end
        prev={x=pos.x,y=pos.y,t=t,kind=kind,dx=dx,dy=dy,hp=history}
    end
end
