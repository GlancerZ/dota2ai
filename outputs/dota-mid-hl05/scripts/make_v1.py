from pathlib import Path
folder=Path(__file__).resolve().parents[1]
s=(folder/'policies/hl03.lua').read_text()
def edit(x,y):
    global s
    assert s.count(x)==1,x
    s=s.replace(x,y)
def block(x,y,b):
    edit(s[s.index(x):s.index(y,s.index(x)+1)],b)
edit('local recover=false','local recover=false\nlocal heldUnit=nil')
edit('    local loc=bot:GetLocation()','    local cfg=PROFILE[id] or {}\n    local loc=bot:GetLocation()')
edit('    local SCORES=MATRIX and (MATRIX[name] or MATRIX.default)','    local delay=8/30')
edit('    local hp=bot:GetHealth()', '''    local allies=bot:GetNearbyTowers(1500,false)
    local hp=bot:GetHealth()''')
edit('    local function duelSpell()', '''    if heldUnit then
        if hold>t and not visible(heldUnit) then hold=t end
        if hold<=t then heldUnit=nil end
    end
    local function duelSpell()''')
edit("not bot:IsFacingLocation(foe:GetLocation(),36)","not bot:IsFacingLocation(foe:GetLocation(),48)")
edit("        return spell(bot,name,{u=foe,d=fd})","""        local a,style=spell(bot,name,{u=foe,d=fd})
        if a and name=='puck' and fd>315 then return end
        return a,style""")
edit("local function hit(u,kind)","local function hit(u,kind)")
edit("        hold=t+point+.24+min(.43,max(0,d-range)/ms)","""        heldUnit=u
        hold=t+point+(cfg.follow or .20)+min(.50,max(0,d-range)/ms)""")
edit("if kind==5 then stampUnit(u).attempt=t end","if kind==5 or kind==6 then stampUnit(u).attempt=t end")
block("    local function forecast(u,sources,eta)","    local score,best,kind",'''    -- Roll forward the visible attack clocks. Each mark is an expected incoming
    -- attack (damage after armor), including projectiles already in flight.
    local function forecast(u,sources,towers,eta)
        local before,loss,after,soonest,attackers,air=0,0,0,9,0,0
        local function mark(dt,dmg)
            if dt>=-.06 then
                soonest=min(soonest,dt)
                if dt<=eta-4/30 then before=before+dmg end
                if dt<=eta+.0001 then loss=loss+dmg end
                if dt<=eta+4/30 then after=after+dmg end
            end
        end
        local function add(source)
            if visible(source) and source:GetAttackTarget()==u then
                local r=source:GetAttackRange()
                local d=dist(source:GetLocation(),u:GetLocation())
                local f=r>320 and d/max(1,source:GetAttackProjectileSpeed()) or 0
                local period0=source:GetSecondsPerAttack()
                local release=source:GetLastAttackTime()+period0-now
                if release<-.055 then release=source:GetAttackPoint()+max(0,d-r)/325 end
                if d<r+130 and period0>.3 then
                    local x=u:GetActualIncomingDamage(source:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)
                    attackers=attackers+1
                    mark(release+f,x)
                    mark(release+period0+f,x)
                end
            end
        end
        for _,source in ipairs(sources) do add(source) end
        for _,source in ipairs(towers) do add(source) end
        for _,q in ipairs(u:GetIncomingTrackingProjectiles()) do
            local caster=q.caster
            if q.is_attack and caster~=bot and visible(caster) then
                local dt=dist(q.location,u:GetLocation())/max(1,caster:GetAttackProjectileSpeed())
                local x=u:GetActualIncomingDamage(caster:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)
                mark(dt,x)
                if dt<=eta then air=air+x end
            end
        end
        return loss,before,after,soonest,attackers,air
    end
''')
edit("    local soon,stand,focus=1e4,nil,nil","    local soon,stand,focus=1e4,nil,nil\n    local threats=bot:GetNearbyTowers(1500,true)")
block('        local eta=max(8/30','        if k==5 then\n            if h<=275', '''        local fly=ranged and min(d,range)/proj or 0
        local eta=max(delay+extra/ms+.07,cd)+point+fly-(cfg.advance or (ranged and .087 or .066))
        local bonus=k==5 and (cfg.axe or 0)*(ranged and 4 or 8) or 0
        local dmg=max(1,u:GetActualIncomingDamage(damage+bonus,DAMAGE_TYPE_PHYSICAL))
        local predicted,pre,post,first,n,air=forecast(u,k==5 and own or enemy,k==5 and allies or threats,eta)
        local w=cfg.physics or .76
        local drop=predicted*w+eta*slope*(1-w)
        local left=h-drop
        local z=left/dmg
        local band=drop<18 and 0 or (drop<55 and 1 or 2)
        local key=modeId*1000+band*100+10+max(-5,min(12,math.floor(z*4+.5)))
        local reach=cfg.reach or (ranged and 128 or 104)
        local ok=t>=hold and not unsafe(loc) and cd<.35 and extra<=reach and not recover and hp>.155
        local risk=0
        if fd<2000 then
            local gap=dist(foe:GetLocation(),p)-foe:GetAttackRange()
            if foe:GetAttackTarget()==u then risk=1 elseif gap<60 then risk=.45 elseif gap<200 then risk=.15 end
        end
        local nowScore=max(0,1-1.37*max(0,abs(z-.57)-.16))
        local later=(h-post*w-(eta+4/30)*slope*(1-w))/dmg
        local waitScore=max(0,1-1.37*max(0,abs(later-.57)-.16))
        if cfg.collect and h<=270 and d<1100 and eta<=2.1 then
            print(fmt('V5_C %d %d %d %d %d %.0f %.0f %.0f %.1f %.3f %.1f %.1f %.1f %.1f %.1f %.3f %d %.3f %.0f %.2f %d %.2f %.3f',id,step,m.uid,k,h,p.x,p.y,d,dmg,eta,pre,predicted,post,slope,air,first,n,risk,extra,hp,bit(ok),p.z-loc.z,cd))
        end
''')
edit('if untilHit<soon and d<1170 then','if untilHit<soon and d<1170 and not (m.attempt and t-m.attempt<.78) then')
edit('ranged and max(310,range-94) or min(range-10,160)','ranged and max(285,range-(cfg.close or 172)) or min(range-10,160)')
block('        local threshold=1.02','        if rank>score then','''        if m.attempt and t-m.attempt<(cfg.retry or 1.04) then return end
        local threshold=(k==5 and (cfg.cut or 1.03) or (cfg.deny or 1.0))+risk*(cfg.contest or .10)
        if n>=3 and k==5 then threshold=threshold+(cfg.pack or .05) end
        local take=(z<=threshold and z>-.46) or (h<=dmg*.98 and extra<78)
        if not take or h>dmg+134 or (k==6 and soon<(cfg.reserve or .96)) then return end
        local rank=(k==5 and 3 or 0)+nowScore-.27*waitScore-extra/420+.21*risk
        if k==5 and u:GetAttackRange()>320 then rank=rank+.15 end
''')
edit('    if t<hold then return end', '''    if t<hold then return end
    local function use(a,style)
        local dest=foe:GetLocation()
        if name=='puck' then dest=behind(loc,80) end
        hold=t+.36;castAt=t+1
        return 9,{u=foe,goal=dest,ability=a,mode=style}
    end''')
edit('    if ranged and fd<440 and hp<.57 and castAt<t then','    if ranged and fd<440 and hp<.57 and castAt<t and (not best or hp<.34) then')
for v in ['.3','.31']:
    edit('            hold=t+'+v+''';castAt=t+1
            return 9,{u=foe,goal=foe:GetLocation(),ability=a,mode=style}''','            return use(a,style)')
edit('''                hold=t+.35;castAt=t+1
                return 9,{u=foe,goal=foe:GetLocation(),ability=a,mode=style}''','                return use(a,style)')
edit('soon>1.52','soon>(cfg.trade or 1.43)')
edit('soon>1.05 and fd<850','soon>(cfg.withdraw or 1.05) and fd<850')
edit('focus:GetLocation(),415','focus:GetLocation(),cfg.offset or 380')
(folder/'policies/v1.lua').write_text(s)
