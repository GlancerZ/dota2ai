local plan={trail={},last=-100,mode='lane',p={.2,.5,.2,.5},nextEye=0,nextHit=0,nextDrink=0,tries=0,
            settled=0,sent=0,retry=0}
local function inspectLane(id,step,cfg,hp,n,m,fd,loc,bad,threat,pokes,friends,front,focus,tower,tanking,recover)
    if step%8~=0 then return end
    local x={hp,min(n,8)/6,min(m,8)/6,min(fd,1450)/1450,
      max(-1,min(1,(loc.x+loc.y)*(1-2*id)/3200)),min(1,abs(loc.x-loc.y)/1800),bit(bad),
      min(4,threat)/3,min(6,pokes)/5,min(6,friends)/5,front,bit(focus),bit(tower),bit(tanking),bit(recover),min(step/2250,1)}
    for hero=1,6 do x[#x+1]=bit(hero==cfg.heroIndex) end
    if step-plan.last>24 then plan.trail={} end
    plan.last=step
    table.insert(plan.trail,x)
    if #plan.trail>4 then table.remove(plan.trail,1) end
    while #plan.trail<4 do table.insert(plan.trail,1,x) end
    local y=cfg.neural and predict(plan.trail) or {.13269037,.5717768,.30584648,.49276003}
    plan.p=y
    local risk,farm,attack,contest=y[1],y[2],y[3],y[4]
    -- Forecast-conditioned comparison. Risk is costlier at low HP.
    local defend=risk*(1.85-hp)+max(0,.52-hp)*1.12
    local press=attack*.85+contest*.44-risk*.7
    local lane=.31+.32*farm
    if defend>max(press,lane) then plan.mode='guard'
    elseif press>lane and hp>.36 then plan.mode='press'
    else plan.mode='lane' end
    print(fmt('V5_PLAN %d %d %s %.5f %.5f %.5f %.5f',id,step,plan.mode,risk,farm,attack,contest))
end
local function findWard(bot,loc)
    local list=bot.PublicWards and bot:PublicWards() or
        (GetUnitList and UNIT_LIST_ENEMY_WARDS and GetUnitList(UNIT_LIST_ENEMY_WARDS)) or {}
    local target,score=nil,-10000
    for _,u in pairs(list) do
        if visible(u) and not u:IsInvulnerable() then
            local name=u:GetUnitName()
            if name=='npc_dota_observer_wards' or name=='npc_dota_sentry_wards' then
                local d=dist(loc,u:GetLocation())
                local value=(name=='npc_dota_observer_wards' and 1250 or 0)-d
                if d<1020 and value>score then score=value;target=u end
            end
        end
    end
    return target
end
local function field(bot,id,t,step,cfg,loc,foe,fd,hp,unsafe,best,soon,range,ms,walk,hit,inventory,spend)
    local risk,farm,attack,contest=unpack(plan.p)
    local hurt=bot:GetMaxHealth()-bot:GetHealth()
    local thirst=bot:GetMaxMana()-bot:GetMana()
    local danger=unsafe(loc)
    local function log(k,a,b)
        print(fmt('V5_TASK %d %d %s %.2f %.2f',id,step,k,a or 0,b or 0))
    end
    if t>plan.nextDrink and not danger and (hurt>113 or thirst>180) and (fd>685 or hp<.30 and fd>475)
       and (not best or hp<.36) then
        local b=inventory('item_bottle')
        if b and b:GetCurrentCharges()>0 then
            plan.nextDrink=t+3.25
            log('sip',hurt,thirst)
            return spend(b,'self')
        end
    end
    if danger or hp<.20 then plan.trip=nil;plan.commit=nil;return end
    if cfg.vision and t>13 and t<264 and (loc.x^2+loc.y^2<1320^2) then
        local ward=findWard(bot,loc)
        if ward then
            if plan.commit and t<plan.commit and risk<.66 and hp>.35 then return 0 end
            local pos=ward:GetLocation()
            local d=dist(pos,loc)
            local valuable=ward:GetUnitName()=='npc_dota_observer_wards'
            -- Don't give up a creep or walk into a trade to take a lone sentry.
            local spare=not best and soon>1.05 and (d<range+145 or fd>680)
            if (valuable or spare) and t>=plan.nextHit and not unsafe(pos) and hp>.28 and
              d<range+min(565,ms*1.75) and (risk<.62 or hp>.66) then
                plan.commit=t+min(2.85,1.12+max(0,d-range)/ms)
                plan.nextHit=t+.72
                log('remove',d,ward:GetHealth())
                return hit(ward,8)
            end
        end
        if t>=plan.nextEye and plan.tries<10 and hp>.3 then
            local item=inventory('item_ward_observer') or inventory('item_ward_sentry') or inventory('item_ward_dispenser')
            if item and (not best or t<32) then
                -- Use the actual active item after the cast. Failed orders do not
                -- advance a counter. The second charge here is a plain sentry.
                local first=item:GetName()~='item_ward_sentry'
                local a=(id==0 and 1 or -1)
                local direct=Vector(-246-290*a,-144+170*a,128)
                local flank=Vector(-268-612*a,-175-147*a,128)
                local pt=direct
                if first then
                    local beforeWave=fd>=1300 and t<35
                    local guard=plan.mode=='guard' or risk>.33 or (beforeWave and range>350)
                    if guard and dist(loc,flank)<525 and not unsafe(flank) then pt=flank end
                else
                    -- Cover the lane crossing, biased toward the visible approach.
                    local bias=0
                    if fd<1200 then
                        local at=foe:GetLocation()
                        bias=max(-115,min(115,(at.x-at.y)*.25))
                    end
                    pt=Vector(-240-161*a+bias,-160-132*a-bias,128)
                end
                local d=dist(loc,pt)
                local scan=fd<1250 and (soon>.8 or t>54) and t>=(range>350 and 42 or 36)
                if (first or scan or t>82) and d<1100 and not unsafe(pt) and (risk<.58 or hp>.67) then
                    if d>455 then
                        if not best and (risk<.37 or fd>725) then return walk(pt) end
                    else
                        plan.nextEye=t+2.25;plan.tries=plan.tries+1
                        log('plant',pt.x,pt.y)
                        print(fmt('V5_EYE %d %d %s %d %d',id,step,item:GetName(),item:GetCurrentCharges(),
                            item.GetSecondaryCharges and item:GetSecondaryCharges() or -1))
                        hold=t+.72
                        return 9,{ability=item,mode='point',goal=pt}
                    end
                end
            end
        end
    end
    if cfg.river and t>=112 and t<265 then
        local cycle=t<180 and 120 or 240
        local need=min(1,hurt/325+thirst/450)
        if plan.trip and (cycle~=plan.trip.cycle or t>cycle+14 or (fd<440 and hp<.36)) then
            plan.trip=nil;plan.settled=cycle
        end
        if not plan.trip and plan.settled~=cycle and t>=cycle-6.5 and t<cycle+4 and not best and hp>.265 then
            local high=-999
            local choice
            for bank=0,1 do
                local pt=bank==0 and Vector(-1640,1112,0) or Vector(1180,-1216,0)
                local nr=bank
                if not bot.PublicRune then
                    nr=bank==0 and RUNE_POWERUP_1 or RUNE_POWERUP_2
                    pt=GetRuneSpawnLocation(nr)
                end
                if pt then
                    local length=dist(loc,pt)
                    local challenged=fd<1350 and dist(foe:GetLocation(),pt)<length-120
                    local val=.55+need*.85-.44*farm-.18*contest-risk*.59-.13*length/ms
                         +(bank==(cycle==120 and cfg.bank or 1-cfg.bank) and .22 or 0)-(challenged and .32 or 0)
                    if val>high and length<2530 then
                        high=val;choice={pt=pt,slot=nr,cycle=cycle,bank=bank}
                    end
                end
            end
            if choice and high>-.23 then
                plan.trip=choice;plan.sent=0;plan.retry=0
                log('river',choice.bank,high)
            end
        end
        local route=plan.trip
        if route then
            local d=dist(loc,route.pt)
            local avail=nil
            if t>=cycle+.03 then
                if bot.PublicRune then avail=bot:PublicRune(route.pt)
                elseif IsLocationVisible(route.pt) and GetRuneStatus(route.slot)==RUNE_STATUS_AVAILABLE then avail=route.slot end
            end
            if (plan.sent>0 and t>plan.retry and (not avail or plan.sent>=2)) or (t>cycle+1 and d<130 and not avail) then
                log('leave',route.bank,d)
                plan.trip=nil;plan.settled=cycle
            elseif avail and d<260 and t>=plan.retry then
                plan.sent=plan.sent+1;plan.retry=t+1.63;hold=t+1.20
                log('grab',route.bank,d)
                return 4,{goal=route.pt,rune=avail}
            elseif t<plan.retry or d<55 then return 0
            else
                local k,v=walk(route.pt);return k and 4 or 0,v
            end
        end
    end
    if plan.mode=='guard' and not best and fd<620 and hp<.5 and risk>.29 and t>=walkAt and not plan.trip then
        log('cover',risk,hp)
        return walk(Vector(loc.x+(id==0 and -1 or 1)*186,loc.y+(id==0 and -1 or 1)*156,loc.z))
    end
end
