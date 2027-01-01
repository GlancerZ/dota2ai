    if cfg.delivery and t>nextDrink and not unsafe(loc) then
        local bottle=inventory('item_bottle')
        local dmg=bot:GetMaxHealth()-bot:GetHealth()
        local mana=bot:GetMaxMana()-bot:GetMana()
        if bottle and (dmg>(cfg.sip or 122) or (mana>130 and dmg>55) or mana>260) then
            local safe=fd>(cfg.sipGap or 735) or (fd>botRange+185 and not focusFire)
            if safe and (not best or hp<.32) and t>=hold then
                nextDrink=t+3.05
                print(fmt('V5_DRINK %d %d %.0f %.0f %d',id,step,dmg,mana,bottle:GetCurrentCharges()))
                if hp>.17 then recover=false end
                return spend(bottle,'self')
            end
            if not safe and hp<.31 and not best then return walk(behind(loc,298)) end
        end
    end

