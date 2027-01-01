"""Public information about competition for a last hit or deny.
A competing hero's order queue and future orders are never queried. The last
attack clock is admissible only when it was released in continuous local view.
"""
sight="""    if not visible(foe) then
        seenFoe,seenSince,lastContact=nil,nil,nil
    else
        if foe~=seenFoe or not lastContact or now-lastContact>.19 then
            seenFoe=foe;seenSince=now
        end
        lastContact=now
    end
"""
read="""    -- Seconds until earliest competing contact, based on visible data only.
    local function challenge(u,dmg)
        local aim,cool,air,chase,relative,power,shoot,committed,swing,walk,front=4,3,4,3,3,1,0,0,0,0,0
        if visible(foe) and seenSince and seenFoe==foe then
            local gap=dist(foe:GetLocation(),u:GetLocation())
            local radius=max(1,foe:GetAttackRange())
            local speed=max(1,foe:GetCurrentMovementSpeed())
            local duration=max(.31,foe:GetSecondsPerAttack())
            local stamp=foe:GetLastAttackTime()
            local locked=foe:GetAttackTarget()==u
            local fired=stamp>=seenSince and stamp<=now+.035 and stamp>0
            local pt=max(.10,foe:GetAttackPoint())
            local travel=radius>350 and min(gap,radius)/max(1,foe:GetAttackProjectileSpeed()) or 0
            if u.GetIncomingTrackingProjectiles then
                for _,a in ipairs(u:GetIncomingTrackingProjectiles()) do
                    if a.is_attack and a.caster==foe then
                        air=min(air,dist(a.location,u:GetLocation())/max(1,foe:GetAttackProjectileSpeed()))
                    end
                end
            end
            cool=fired and max(0,stamp+duration-now-pt) or 0
            if locked and foe.GetAnimCycle and foe.GetAnimActivity then
                local a=foe:GetAnimCycle()
                if a and a>=0 and a<1 then swing=a end
            end
            chase=max(0,gap-radius)/speed
            relative=(gap-radius)/radius
            power=u:GetActualIncomingDamage(foe:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)/dmg
            shoot=bit(radius>350)
            committed=bit(locked)
            walk=bit(foe:GetAttackTarget()~=nil)
            if foe.IsFacingLocation and foe:IsFacingLocation(u:GetLocation(),28) then front=1 end
            aim=min(air,max(cool,chase)+pt+travel)
        end
        return {aim,cool,air,chase,relative,power,shoot,committed,swing,walk,front,bit(u:GetAttackRange()>320)}
    end
"""
more="""local function extend(x,contest)
    local eta=x[6]
    for _,n in ipairs(contest) do x[#x+1]=n end
    x[#x+1]=contest[1]-eta
    x[#x+1]=contest[3]-eta
    x[#x+1]=x[4]-contest[6]
    x[#x+1]=(x[5]-contest[6])
    return x
end
"""
FIELDS=['foeEta','foeCool','foeAir','foeWalk','foeReach','foeDamage','foeRanged','foeTarget','foeCycle','foeBusy','foeFacing','rangedCreep']
def edit(s,before,after):
    assert s.count(before)==1,before
    return s.replace(before,after)
def augment(source,forest=None):
    s=edit(source,'local lastMode=0','local lastMode=0\nlocal seenFoe,seenSince,lastContact=nil,nil,nil')
    k='    local fd=visible(foe) and dist(loc,foe:GetLocation()) or 9999'
    s=edit(s,k,k+'\n'+sight)
    k='    local function consider(u,k)'
    s=edit(s,k,read+k)
    k='        if cfg.collect and h<=270 and d<1100 and eta<=2.1 then'
    s=edit(s,k,"""        local contest=nil
"""+k+"""
            if ok and h<=230 and eta<=1.98 then
                contest=challenge(u,dmg)
                local terms={}
                for j,val in ipairs(contest) do terms[j]=fmt('%.5f',val) end
                print(fmt('V5_RACE %d %d %d %.2f %.2f %s',id,step,m.uid,more,airLate,table.concat(terms,' ')))
            end""")
    if forest is not None:
        # Include the new scorer in a local closure. Keep the old one for ablations.
        formula=forest[forest.index('local nodes='):]+'\nreturn timing\n'
        s='local raceScore=(function()\n'+formula+'end)()\n'+more+s
        k='        -- A last hit consumes the next attack cycle.'
        s=edit(s,k,"""        if (cfg.race or 1)>0 then
            contest=contest or challenge(u,dmg)
            local function tune(e,x,y,z,flight,g,w,l)
                local test=extend(features(h,dmg,e,x,y,z,slope,flight,first,n,risk,extra,ranged,k,p.z-loc.z,d),contest)
                local a,b,c=raceScore(test)
                local weight=cfg.race or 1
                return g+weight*(a-g),w+weight*(b-w),l+weight*(c-l)
            end
            gone,hit0,early=tune(eta,pre,predicted,post,air,gone,hit0,early)
            gone1,hit1,early1=tune(eta+4/30,predicted,post,more,airLate,gone1,hit1,early1)
            if cfg.collect then
                print(fmt('V5_RISK %d %d %d %.4f %.4f %.4f %.4f %.4f %.4f',id,step,m.uid,gone,hit0,early,gone1,hit1,early1))
            end
        end
"""+k)
    return s
