"""Discount a prospective strike by a dying melee creep.
Use public targeting and armor only. Incoming missiles already counted separately
by forecast are deliberately excluded from this one-level reciprocal calculation."""
from scripts.race import edit
survival="""    local function credible(source,enemies,dt)
        local remain=source:GetHealth()
        if remain>232 or dt<.010 or dt>1.075 then return 1 end
        local loc0=source:GetLocation()
        for _,other in ipairs(enemies) do
            if visible(other) and other:GetAttackTarget()==source then
                local r0=other:GetAttackRange()
                local d0=dist(other:GetLocation(),loc0)
                local period0=other:GetSecondsPerAttack()
                if d0<r0+130 and period0>.3 then
                    local wind=other:GetLastAttackTime()+period0-now
                    if wind<-.055 then wind=other:GetAttackPoint()+max(0,d0-r0)/325 end
                    if r0>320 then wind=wind+d0/max(1,other:GetAttackProjectileSpeed()) end
                    if wind<dt-.001 then
                        remain=remain-source:GetActualIncomingDamage(other:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)
                    end
                end
            end
        end
        return sourceChance(remain,dt,enemies==own)
    end
"""
patch="""                    if cfg.sourceRisk and r<=320 and now-source:GetLastAttackTime()<=period0+.01 and
                        release>=.01 and release<=eta+8/30+.001 and source:GetHealth()<=232 then
                        local prob=credible(source,sources==own and enemy or own,release)
                        if prob<.90 then
                            if cfg.traceSurvival and not hxAnnounced[source] then
                                hxAnnounced[source]=true
                                print(fmt('V5_SWINGRISK %d %d %d %.4f %.4f %.2f %d',id,step,source:GetHealth(),prob,release,x,bit(sources==own)))
                            end
                            x=x*(1-cfg.sourceRisk*(1-prob))
                        end
                    end
"""
def augment(s,code):
    assert 'local function sourceChance(' in code and 'cfg.sourceRisk' not in s
    a='    local function forecast(u,sources,towers,eta)'
    s=edit(s,a,survival+'    local hxAnnounced=cfg.traceSurvival and {} or nil\n'+a)
    b='                    attackers=attackers+1'
    return code+'\n'+edit(s,b,patch+b)
