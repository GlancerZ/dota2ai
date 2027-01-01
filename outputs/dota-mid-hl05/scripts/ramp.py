"""Optional public elevation-aware positioning and spending."""
from scripts.race import edit
def augment(s):
    key='                            score=score+add;cs=cs+1'
    s=edit(s,key,"""                            if cfg.rampSpell and ranged and v.l.z-loc.z>65 and
                               ratio>(cfg.rampMana or .26) then
                                add=add+(cfg.rampBonus or .33)
                            end
"""+key)
    key='    if unsafe(stand) then return walk(behind(loc,180)) end'
    s=edit(s,key,"""    -- Be willing to stand closer when below a visible wave, backed
    -- by allied creeps, and clear of tower aggro and close enemy pressure.
    if cfg.rampWalk and ranged and target.z-loc.z>65 and not retreating and
       not danger and hp>(cfg.rampHp or .55) and friend>0 and not focusFire and
       soon>.30 and soon<2.60 and not nearTower and fd>max(490,botRange-30) then
        local spot=behind(target,min(range-65,cfg.rampGap or 211))
        if dist(loc,spot)<681 and not unsafe(spot) and
           (fd>1500 or dist(spot,foe:GetLocation())>=min(fd-95,max(348,botRange-42))) then
            stand=spot
            if cfg.collect then print(fmt('V5_RAMP %d %d %d %.0f %.0f %.0f %.3f',id,step,stampUnit(focus).uid,target.z-loc.z,fd,dist(loc,stand),soon)) end
        end
    end
"""+key)
    return s
