    -- Compare the next spell with a readily available attack. The score uses
    -- one last hit as the unit, a finite mana budget, and public target positions.
    local function laneSpell()
        if cfg.magic==false or castAt>t or bot:IsSilenced() or #enemy==0 then return end
        local mana=bot:GetMana()
        if mana<45 then return end
        local ratio=mana/max(1,bot:GetMaxMana())
        local arm,top,method,dest,lock,expect,pokes,will,tech=nil,-999,nil,nil,0,0,0,0,nil
        local function readySpell(n)
            local a=bot:GetAbilityByName(n)
            if exists(a) and a:GetLevel()>=1 and not a:IsHidden() and a:IsFullyCastable() then return a end
        end
        local function special(a,key,default)
            local x=0
            if a.GetSpecialValueInt then x=a:GetSpecialValueInt(key)
            elseif a.GetSpecialValueFor then x=a:GetSpecialValueFor(key) end
            if not x or x<=0 or x>10000 then return default end
            return x
        end
        local unitSet={}
        for _,u in ipairs(enemy) do
            if visible(u) and not u:IsInvulnerable() then
                local m=memo[u]
                local l,h=u:GetLocation(),u:GetHealth()
                if m and m.slope then
                    unitSet[#unitSet+1]={u=u,l=l,d=dist(loc,l),h=h,m=m,range=u:GetAttackRange()>320}
                end
            end
        end
        if #unitSet==0 then return end
        local foePoint=fd<1450 and foe:GetLocation() or nil
        local function dot(a,b) return a.x*b.x+a.y*b.y end
        local function center(a,b,r)
            return Vector(a.x+(b.x-a.x)*r,a.y+(b.y-a.y)*r,a.z)
        end
        local function line(q,limit,width,spread)
            local len=max(1,dist(loc,q))
            local vx,vy=(q.x-loc.x)/len,(q.y-loc.y)/len
            return function(l)
                local x,y=l.x-loc.x,l.y-loc.y
                local d=x*vx+y*vy
                if d>=-30 and d<=limit and abs(x*vy-y*vx)<width+spread*max(0,d) then return max(0,d) end
            end
        end
        local function circle(q,rad)
            return function(l)
                local d=dist(q,l)
                if d<rad then return d end
            end
        end
        local function value(a,style,z,inside,power,warmup,flight,pause,tax,shape)
            local hit=0
            local cs,maybe,crowd=0,0,0
            local score=0
            if foePoint and inside(foePoint) then
                hit=1
                local weak=foe:GetHealth()/max(1,foe:GetMaxHealth())
                score=(cfg.poke or .49)+max(0,.6-weak)*.65
                if foe:GetHealth()<power*.63 and fd<1000 then score=score+1.12 end
            end
            for _,v in ipairs(unitSet) do
                local distance=inside(v.l)
                if distance then
                    crowd=crowd+1
                    if v.h<power+240 and (not v.m.attempt or t-v.m.attempt>.93) then
                        local dt=delay+warmup+distance/flight
                        local raw=forecast(v.u,own,allies,dt)
                        local left=v.h-(cfg.spellPhys or .76)*raw-(1-(cfg.spellPhys or .76))*dt*v.m.slope
                        local dmg=power*(cfg.spellScale or 1.0)
                        if shape=='arrow' then
                            local earlier=0
                            for _,w in ipairs(unitSet) do
                                if w.d+10<v.d and inside(w.l) then earlier=earlier+1 end
                            end
                            dmg=dmg*.87^earlier
                        end
                        if left>1 and left<=dmg*.995 then
                            local add=v.range and (cfg.rangeValue or 1.25) or 1.0
                            if left<.13*dmg and raw>0 then add=add*.79 end
                            if v.h<=damage and v.d<=range and cd<.3 and not v.range then add=add*.79 end
                            if v.d>range+115 or cd>.47 then add=add+.13 end
                            if v.u==best then add=add*.53 end
                            score=score+add;cs=cs+1
                        elseif left>-7 and left<dmg*1.14 then
                            score=score+.22;maybe=maybe+1
                        end
                    end
                end
            end
            if cs==0 and hit==0 then return end
            local utility=score+min(3,crowd)*.038-tax-(cfg.scarce or .25)*max(0,.75-ratio)
            if hit>0 and cs>0 then utility=utility+.11 end
            if utility>top then
                top=utility;arm=a;method=style;dest=z;lock=pause;expect=cs;pokes=hit;will=maybe;tech=shape
            end
        end
        local function points(maxD,fn)
            -- Evaluate targets and the midpoints between units only when a useful
            -- combination is possible. Never aim at a hidden position.
            for i,v in ipairs(unitSet) do
                if v.d<=maxD then
                    fn(v.l)
                    if foePoint and fd<maxD and dist(foePoint,v.l)<605 then fn(center(v.l,foePoint,.48)) end
                    for j=1,i-1 do
                        local w=unitSet[j]
                        if w.d<maxD and (w.h<300 or v.h<300) and dist(v.l,w.l)<510 then fn(center(v.l,w.l,.5)) end
                    end
                end
            end
        end
        if name=='void_spirit' then
            local a=readySpell('void_spirit_resonant_pulse')
            if a then
                local power=special(a,'damage',60+50*(a:GetLevel()-1))
                local radius=special(a,'radius',500)
                value(a,'self',loc,circle(loc,radius-18),power,.037,1200,.26,fd>1020 and .15 or -.04,'pulse')
            end
        elseif name=='puck' then
            local a=readySpell('puck_illusory_orb')
            if a then
                local dmg=special(a,'damage',70+60*(a:GetLevel()-1))
                local speed=special(a,'orb_speed',651)
                points(1250,function(l) value(a,'point',l,line(l,1390,201,0),dmg,.15,speed,.31,.01,'orb') end)
            end
            a=readySpell('puck_waning_rift')
            if a then
                local dmg=special(a,'damage',60+40*(a:GetLevel()-1))
                local function rift(l)
                    if dist(loc,l)<=337 and not unsafe(l) and (not foePoint or dist(l,foePoint)>=min(231,fd-50) or hp>.64) then
                        value(a,'point',l,circle(l,377),dmg,.13,1e6,.28,.13,'rift')
                    end
                end
                rift(behind(loc,80))
                for _,v in ipairs(unitSet) do
                    if v.d<690 then rift(center(loc,v.l,min(.71,321/max(1,v.d)))) end
                end
            end
        elseif name=='nevermore' then
            local angle=bot:GetFacing()*math.pi/180
            for i=1,3 do
                local a=readySpell('nevermore_shadowraze'..i)
                if a then
                    local d=special(a,'shadowraze_range',200+(i-1)*250)
                    local l=Vector(loc.x+d*math.cos(angle),loc.y+d*math.sin(angle),loc.z)
                    local dmg=special(a,'shadowraze_damage',85+65*(a:GetLevel()-1))
                    value(a,'self',loc,circle(l,231),dmg,.58,1e6,.78,0,'raze'..i)
                end
            end
        elseif name=='dragon_knight' then
            local a=readySpell('dragon_knight_breathe_fire')
            if a then
                local dmg=special(a,'damage',80+80*(a:GetLevel()-1))
                points(737,function(l)
                    local target=center(loc,l,min(.98,485/max(1,dist(loc,l))))
                    value(a,'point',target,line(target,715,135,.125),dmg,.25,1030,.46,.02,'breathe')
                end)
            end
        elseif name=='windrunner' then
            local a=readySpell('windrunner_powershot')
            if a then
                local dmg=special(a,'powershot_damage',170+100*(a:GetLevel()-1))
                points(1260,function(l)
                    value(a,'point',l,line(l,1550,109,0),dmg,1.07,3000,1.23,fd<440 and .36 or .10,'arrow')
                end)
            end
        elseif name=='ember_spirit' then
            local a=readySpell('ember_spirit_sleight_of_fist')
            if a then
                local rad=special(a,'radius',250)-15
                local dmg=damage*(cfg.fist or .72)
                local function sleight(l)
                    local q=center(loc,l,min(1,621/max(1,dist(loc,l))))
                    value(a,'point',q,circle(q,rad),dmg,.12,1300,.43,.04,'fist')
                end
                points(820,sleight)
            end
        end
        local extra=(best and (kind==5 and .62 or .29) or soon<.20 and .15 or 0)
        if arm and top>(cfg.nuke or 1.02)+extra then
            print(fmt('V5_MAGIC %d %d %s %.3f %d %d %d %.0f %.0f %.1f',id,step,tech,top,expect,will,pokes,dest.x,dest.y,mana))
            hold=t+lock;castAt=t+max(.66,lock)
            return 9,{ability=arm,mode=method,goal=dest}
        end
    end
    if hp>.24 or fd>680 then
        local k,a=laneSpell()
        if k then return k,a end
    end

