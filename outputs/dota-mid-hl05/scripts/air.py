"""Credit our own visible, already released projectile before paying mana.
A queued attack or an intended target is not evidence of a launch."""
def augment(s):
    def edit(k,v):
        nonlocal s
        assert s.count(k)==1,k
        s=s.replace(k,v)
    key="        print(fmt('CS_F "
    edit(key,"""        if ranged and target and memo[target] and visible(target) and now-stamp<flight+.035 then
            memo[target].flightAt=t+flight-(now-stamp)
        end
"""+key)
    key='                        if left>1 and left<=dmg*.995 then'
    edit(key,"""                        if cfg.airCredit~=false and ranged and v.m.attempt and t-v.m.attempt<1.80 then
                            local ownETA=(v.m.flightAt or -1)-t
                            if v.u.GetIncomingTrackingProjectiles then
                                for _,projectile in ipairs(v.u:GetIncomingTrackingProjectiles()) do
                                    if projectile.is_attack and projectile.caster==bot then
                                        ownETA=dist(projectile.location,v.l)/max(1,proj)
                                        break
                                    end
                                end
                            end
                            if ownETA>=-.036 and ownETA<=dt+.015 then
                                local selfHit=v.u:GetActualIncomingDamage(damage+4*(cfg.axe or 0),DAMAGE_TYPE_PHYSICAL)
                                local slope=(v.l.z-loc.z)>65 and (cfg.uphill or .78) or 1
                                local prior=left
                                left=left-(cfg.airFactor or .93)*selfHit*slope
                                if cfg.collect and prior>1 and prior<dmg and not (v.m.scored==step) then
                                    v.m.scored=step
                                    print(fmt('V5_CREDIT %d %d %d %.3f %.1f %.1f',id,step,v.m.uid,ownETA,prior,left))
                                end
                            end
                        end
"""+key)
    return s
