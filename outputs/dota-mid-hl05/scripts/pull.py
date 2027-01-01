"""Melee approach options. Draw nearby creeps with a short attack command,
then retreat with a newly queued move, keeping the same reaction floor on both."""
from pathlib import Path
root=Path(__file__).resolve().parent.parent/'policies'
def augment(s):
    def insert(k,text):
        nonlocal s
        assert s.count(k)==1,k
        s=s.replace(k,text+k)
    insert('local recover=false','local drawAt,drawPos,drawDone,drawPeak,drawCount=-99,nil,false,0,0\n')
    insert('    if not bot:IsAlive() or gap then memo={}',"""    if not bot:IsAlive() or gap then drawPos=nil;drawDone=true;drawAt=-99 end
""")
    insert('    local function hit(u,kind)',"""    if drawPos then
        -- The first move is a separate decision at the next four-tick observation.
        -- Releasing an attack command never bypasses execution checks or delay.
        local age=t-drawAt
        if age<2.4 and age>.28 then
            local active=0
            for _,u in ipairs(enemy) do
                if visible(u) and u:GetAttackTarget()==bot then active=active+1 end
            end
            drawPeak=max(drawPeak,active)
        end
        if not drawDone and age<.51 then
            drawDone=true;walkAt=t+.30
            return 3,{walk=true,goal=drawPos}
        elseif age>=2.4 then
            print(fmt('V5_DRAWN %d %d %d %d %.1f %.2f',id,step,drawCount,drawPeak,dist(loc,drawPos),hp))
            drawPos=nil
        end
    end
""")
    insert('    if retreating and not danger and soon>',"""    if cfg.pull and not ranged and t-drawAt>(cfg.pullGap or 6.0)
        and (botRange>325 or cfg.pullAny) and fd<1190 and fd>range+94
        and not danger and not foe:IsInvulnerable() and hp>(cfg.pullLife or .42) and
        threatened==0 and friend>0 and pokeZone>=1 and soon>(cfg.pullSlack or .91) and not recover then
        local count,slack,nearest=0,9999,9999
        for _,u in ipairs(enemy) do
            if visible(u) and u:GetAttackRange()<320 then
                local r=dist(loc,u:GetLocation())
                if r<(cfg.pullRadius or 466) then
                    count=count+1
                    nearest=min(nearest,r)
                    slack=min(slack,u:GetHealth())
                end
            end
        end
        local goal=behind(loc,cfg.pullBack or 318)
        if count>=(cfg.pullCount or 1) and slack>(cfg.pullReserve or 158) and not unsafe(goal) then
            drawPos=goal;drawPeak=0;drawCount=count;drawDone=false;drawAt=t
            local q=foe:GetLocation()
            print(fmt('V5_DRAW %d %d %d %.1f %.1f %.1f %.2f',id,step,count,slack,nearest,fd,hp))
            return 7,{once=true,u=foe,goal=Vector(q.x,q.y,q.z)}
        end
    end
""")
    return s
