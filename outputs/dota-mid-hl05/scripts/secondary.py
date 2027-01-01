"""Explore a second low-level spell with normal visibility and a real mana cost.
No post-cast retargeting. The delayed command fixes a point from the current view."""
from scripts.race import edit

learn="""    if cfg.secondary then
        local key=cfg.secondary
        local extra=bot:GetAbilityByName(key)
        if exists(extra) and extra:GetLevel()>0 then
            if cfg.secondaryOnce and not cfg.learnedSecond then
                cfg.learnedSecond=true
                if name=='ember_spirit' then
                    cfg.skills={'ember_spirit_flame_guard','ember_spirit_sleight_of_fist',key}
                elseif name=='void_spirit' then
                    cfg.skills={'void_spirit_resonant_pulse','void_spirit_dissimilate','void_spirit_aether_remnant'}
                end
            end
            if cfg.secondaryTrace and extra:GetLevel()~=(cfg.secondLevel or -1) then
                cfg.secondLevel=extra:GetLevel()
                local stats={}
                for _,label in ipairs({'damage','damage_per_second','total_damage','duration','radius','damage_radius',
                        'phase_duration','portal_radius','remnant_watch_distance','remnant_damage','impact_damage','pull_duration','damage_creeps'}) do
                    local v=nil
                    if extra.GetSpecialValueFloat then v=extra:GetSpecialValueFloat(label)
                    elseif extra.GetSpecialValueInt then v=extra:GetSpecialValueInt(label) end
                    if v and v>0 then stats[#stats+1]=label..'='..fmt('%.2f',v) end
                end
                if extra.GetAbilityDamage then stats[#stats+1]='ability='..tostring(extra:GetAbilityDamage()) end
                if extra.GetManaCost then stats[#stats+1]='mana='..tostring(extra:GetManaCost()) end
                print(fmt('V5_EXTRA %d %d %s %d %s',id,step,key,cfg.secondLevel,table.concat(stats,' ')))
            end
        end
    end
"""

action="""    if cfg.secondary and not best and not reserve and not targetMe and not nearTower and
       not recover and t>=hold and castAt<t and not bot:IsSilenced() and visible(foe) and
       not foe:IsInvulnerable() and hp>.23 and (threatened<3 or hp>.65) then
        local spell=bot:GetAbilityByName(cfg.secondary)
        if exists(spell) and spell:GetLevel()>0 and not spell:IsHidden() and spell:IsFullyCastable() then
            local key=cfg.secondary
            local range2=cfg.secondRange or 347
            local count=0
            for _,u in ipairs(enemy) do
                if visible(u) and dist(u:GetLocation(),loc)<range2 then count=count+1 end
            end
            local left=bot:GetMana()-(spell.GetManaCost and spell:GetManaCost() or 90)
            local conserve=left<(cfg.secondReserve or 125)
            local use,kind,landing,holdTime=false,'self',loc,.38
            local ratio=foe:GetHealth()/max(1,foe:GetMaxHealth())
            local danger=hp<.40 or ratio<.28
            local pace=cfg.secondGap or .93
            local safe=not conserve or danger
            if key=='void_spirit_dissimilate' then
                use=fd<=range2 and safe and ((soon>pace and (count>=1 or focusFire)) or danger)
                holdTime=cfg.secondHold or 1.57
            elseif key=='void_spirit_aether_remnant' then
                -- Test a single point command only. Confirm actual release in the server log.
                local x=foe:GetLocation()
                landing=behind(x,math.min(118,fd*.33))
                kind='point'
                use=fd<=range2 and fd>141 and not unsafe(landing) and safe and (soon>pace or danger)
            elseif key=='ember_spirit_searing_chains' then
                use=fd<=range2 and safe and (count<=1 or danger) and (soon>pace or danger)
            end
            if use then
                if cfg.secondaryTrace then
                    print(fmt('V5_EXTRAUSE %d %d %s %d %.0f %.3f %.3f %.1f %.3f %d',id,step,key,spell:GetLevel(),fd,hp,ratio,left,soon,count))
                end
                hold=t+holdTime;castAt=t+max(.64,holdTime);heldUnit=nil
                return 9,{mode=kind,goal=landing,ability=spell}
            end
        end
    end
"""
def augment(s):
    k='    local lvx,lvy=0,0'
    s=edit(s,k,learn+k)
    k='    if ranged and fd<440 and hp<.57'
    return edit(s,k,action+k)
