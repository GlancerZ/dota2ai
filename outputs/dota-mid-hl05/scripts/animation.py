"""Only local, visible animation snapshots. Follow an attack from nearby points to its
next reported launch. No new server-side labels, no dependency on hidden entities."""
def augment(s):
    key="    if cfg.collect and t>=30 and t<150"
    assert s.count(key)==1
    s='local motionMemo,motionId={},0\n'+s
    return s.replace(key,"""    if cfg.collect and cfg.animation and t>12 and t<299 then
        local function track(u)
            if not motionMemo[u] then
                motionId=motionId+1
                motionMemo[u]={id=motionId}
            end
            return motionMemo[u]
        end
        local function observed(a,team)
            if not visible(a) then return end
            local ref=track(a)
            local v=a:GetAttackTarget()
            local last=a:GetLastAttackTime()
            if ref.stamp and last>ref.stamp+.0005 and now-last<.22 then
                local victim=visible(v) and track(v).id or -1
                print(fmt('V5_FIRE %d %d %d %d %.4f %.4f',id,step,ref.id,victim,now-last,last))
            end
            ref.stamp=last;ref.tick=t
            if not visible(v) then ref.current=nil;return end
            local dest=track(v)
            if dest.id~=ref.current then ref.current=dest.id;ref.acquired=t end
            local h=v:GetHealth()
            if h>340 then return end
            local r=a:GetAttackRange()
            local q=a:GetLocation()
            local p=v:GetLocation()
            local gap=dist(q,p)
            if gap>r+270 then return end
            local act=a.GetAnimActivity and a:GetAnimActivity() or -1
            local part=a.GetAnimCycle and a:GetAnimCycle() or -1
            local facing=a:GetFacing()*math.pi/180
            local cos=((p.x-q.x)*math.cos(facing)+(p.y-q.y)*math.sin(facing))/max(1,gap)
            local speed=a.GetAttackSpeed and a:GetAttackSpeed() or -1
            print(fmt('V5_MOTION %d %d %d %d %d %.4f %.3f %.3f %.3f %d %.3f %.1f %.1f %.3f %.3f %d %d %.0f',
               id,step,ref.id,dest.id,team,now-last,a:GetSecondsPerAttack(),a:GetAttackPoint(),speed,
               act,part,gap,r,cos,t-ref.acquired,h,a:GetHealth(),a:GetAttackProjectileSpeed()))
        end
        for _,s in ipairs(own) do observed(s,1) end
        for _,s in ipairs(enemy) do observed(s,-1) end
        if nearTower and visible(tower) then observed(tower,-2) end
        for _,s in ipairs(allies) do observed(s,2) end
        if step%15==0 then
            for u,m in pairs(motionMemo) do if m.tick and t-m.tick>4 then motionMemo[u]=nil end end
        end
    end
""".replace("if nearTower and visible(tower)","if visible(tower)")+key)
