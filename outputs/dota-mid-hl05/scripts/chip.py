"""Use the demonstration score only to rank legal chip attacks during free cycles.
Safety, an imminent last hit and an immediate deny take precedence."""
from scripts.race import edit
logic="""    if cfg.chip and not targetMe and not unsafe(loc) and t>=hold and cd<.29 and
       not recover and not retreating and not best and not reserve and hp>(cfg.chipHp or .46)
       and (not nearTower or (friend>=2 and tanking)) and threatened<2 and not focusFire
       and friend>=1 and soon>max(.32,period*(cfg.chipSlack or .84))
       and not (intercept and deadline<(cfg.chipGuard or .58)) and #enemy>0 then
        local units={}
        local least,nearest,count=999,9999,0
        local bias=home.x<0 and 1 or -1
        for _,unit in ipairs(enemy) do
            if visible(unit) and memo[unit] and not unit:IsInvulnerable() then
                local p,h=unit:GetLocation(),unit:GetHealth()
                local d=dist(loc,p)
                least=min(least,h);nearest=min(nearest,d)
                if d<range+46 then count=count+1 end
                units[#units+1]={u=unit,h=h,m=memo[unit],p=p,d=d}
            end
        end
        local chosen,high=nil,cfg.chipFloor or .33153
        for _,v in ipairs(units) do
            local u,m,p,h,d=v.u,v.m,v.p,v.h,v.d
            if h>=160 and d<=range+(cfg.chipReach or 68) and
               not unsafe(p) and (not m.attempt or t-m.attempt>1.08) and m.eta and m.slope then
                local other=660
                for _,w in ipairs(units) do if w~=v then other=min(other,w.h) end end
                local extra=max(0,d-range)
                local dx,dy=p.x-loc.x,p.y-loc.y
                local features=chipVector(h,max(1,u:GetMaxHealth()),d,range,#units,other,least,count,nearest,
                    hp,bias*(loc.x+loc.y)*.70710678,abs(loc.x-loc.y)*.70710678,bias*(dx+dy)*.70710678,abs(dx-dy)*.70710678,m.slope)
                local _,value=chipRank(features)
                if value>high then
                    local dmg=max(1,u:GetActualIncomingDamage(damage+(cfg.axe or 0)*(ranged and 4 or 8),DAMAGE_TYPE_PHYSICAL))
                    local near=forecast(u,own,allies,m.eta)
                    local late=forecast(u,own,allies,m.eta+period)
                    local after=(h-(.8*near+.2*m.slope*m.eta))/dmg-1
                    local follow=(h-(.8*late+.2*m.slope*(m.eta+period)))/dmg-1
                    local challenged=(fd<1300 and dist(foe:GetLocation(),p)<botRange+79)
                    local unsafeNow=challenged and after<1.55 and hp<.77
                    local uncertain=ranged and p.z-loc.z>65 and value<.49
                    if not unsafeNow and not uncertain and after>(cfg.chipLeft or 1.13) and follow>(cfg.chipNext or .22) then
                        chosen={u=u,m=m,value=value,one=after,two=follow,risk=bit(challenged)}
                        high=value
                    end
                end
            end
        end
        if chosen then
            local v=chosen
            print(fmt('V5_PREHIT %d %d %d %.2f %.3f %.3f %.2f %.2f %.2f',id,step,v.m.uid,v.value,v.one,v.two,v.risk,soon,period))
            return hit(v.u,5)
        end
    end
"""
def augment(src,model):
    # Keep the inference table private in the hero VM.
    k='    local exposed=friend==0'
    s=edit(src,k,logic+k)
    return 'local chipRank,chipVector=(function()\n'+model+'\nreturn timing,skillChip\nend)()\n'+s
