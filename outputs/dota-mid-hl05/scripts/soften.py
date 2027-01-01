"""Prepare a future last hit with a real paid attack cycle. A second option uses
quiet time to thin a healthy wave. No state labels or opponent intents enter play."""
from scripts.race import edit
helper=r"""
    local prep={weight=.05}
    local function softChoice(u,m,p,h,d,eta,extra,z,dmg,left,risk,n,slope)
        if cfg.prehit and not unsafe(p) and not targetMe and
           cd<.24 and hp>.43 and threatened==0 and not focusFire and not nearTower and
           (not m.attempt or t-m.attempt>1.12) and eta<1.39 and extra<34 and z>2.15 and
           (not ranged or p.z-loc.z<67) then
            local endt=eta+period
            local ahead=forecast(u,own,allies,endt)
            local health1=left/dmg-1
            local health2=(h-dmg-ahead*.82-slope*endt*.18)/dmg
            local solo=risk<.35 or (fd>590 and risk<.8)
            local priority=(u:GetAttackRange()>320 and .28 or 0)
            local rating=-100
            if health2>.30 and health2<1.22 and health1>1.14 and (solo or health1>1.56) and
               health1<3.9 and n>0 then
                rating=1-math.abs(health2-.75)-.39*risk+priority
            elseif cfg.thin and health2>1.31 and health1>2.1 and h>=.47*u:GetMaxHealth() and
               (solo or health2>2.41) then
                rating=.29-math.abs(health2-1.52)*.033-.08*risk+priority
            end
            if rating>prep.weight then
                prep.unit=u;prep.weight=rating;prep.one=health1;prep.two=health2;prep.risk=risk
            end
        end
    end
"""
check="""        if cfg.prehit and ok and k==5 then softChoice(u,m,p,h,d,eta,extra,z,dmg,left,risk,n,slope) end\n"""
action=r"""
    if cfg.prehit and prep.unit and not danger and not retreating and friend>0 and
        hp>(cfg.groomHp or .54) and soon>max(1.06,period*(cfg.groomTime or .96)) and
        (not intercept or deadline>period+.16) and not best and not reserve then
        local m=stampUnit(prep.unit)
        print(fmt('V5_PREHIT %d %d %d %.2f %.3f %.3f %.2f %.2f %.2f',id,step,m.uid,prep.weight,prep.one,prep.two,prep.risk,soon,period))
        return hit(prep.unit,5)
    end
"""
def augment(s):
    k='    local function consider(u,k)'
    s=edit(s,k,helper+k)
    k='        if not ok or (extra>0 and unsafe(p)) then return end'
    s=edit(s,k,check+k)
    k='    if retreating and not danger and soon>'
    return edit(s,k,action+k)
