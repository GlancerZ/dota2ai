"""Dragon Knight. The recorded bonus is applied on enemy lane creeps only.
The Lua controller uses a calibrated conservative amount per learned level. No
reference to post-game measurements, hidden modifiers, or other players' status."""
from scripts.race import edit
key='        local dmg=max(1,u:GetActualIncomingDamage(damage+bonus,DAMAGE_TYPE_PHYSICAL))'
rule="""        if cfg.wyrmPower and k==5 and name=='dragon_knight' then
            local a=bot:GetAbilityByName('dragon_knight_wyrms_wrath')
            if exists(a) and a:GetLevel()>0 then
                local gross=a:GetLevel()*(cfg.wyrmPower or 0)
                local unitResist=1
                if cfg.wyrmFlag and u.HasModifier and u:HasModifier('modifier_creep_flagbearer') then unitResist=.60 end
                local estimated=gross*unitResist
                if cfg.wyrmTrace and okProbeNow and h<208 and (not m.spellEvent or step-m.spellEvent>=4) then
                    print(fmt('V5_WYRM %d %d %d %d %.1f %.1f %d %d',id,step,m.uid,a:GetLevel(),dmg,estimated,h,bit(ranged)))
                    m.spellEvent=step
                end
                dmg=dmg+estimated
            end
        end
""".replace('okProbeNow','t>=hold')
def augment(s):return edit(s,key,key+'\n'+rule)
