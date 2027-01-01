"""Turn mana into opportunities. Track the recent natural mana refill rate, charge
spending only for marginal spells and give urgent defensive actions priority."""
from scripts.race import edit

track="""    local usable=bot:GetMana()
    if cfg.ration then
        if lastBalance and t-lastBudget>=.95 and t-lastBudget<=1.30 then
            local delta=(usable-lastBalance)/(t-lastBudget)
            if delta>.3 and delta<7.5 and usable<bot:GetMaxMana()-1 then
                refill=.72*refill+.28*delta
            end
        end
        if t-lastBudget>=.95 or not lastBalance then lastBalance=usable;lastBudget=t end
    end
"""
item="""    if cfg.refuel and t>stockAt and not unsafe(loc) and (not best or hp<.285) then
        local mana=bot:GetMana()
        local stick=inventory('item_magic_stick')
        local n=stick and stick.GetCurrentCharges and stick:GetCurrentCharges() or 0
        local lost=bot:GetMaxMana()-mana
        if n>0 and ((hp<.31 and fd<960) or
             (n>=(cfg.minCharges or 4) and missing>=n*12 and lost>=n*12 and
             (hp<(cfg.pulseHP or .65) or mana<(cfg.pulseMana or 114) or n>=9)) or
             (n>=3 and mana<69 and lost>n*12 and soon>.25)) then
            if cfg.budgetTrace then print(fmt('V5_REFUEL %d %d %d %.1f %.1f %.1f %.1f',id,step,n,missing,lost,hp,mana)) end
            return spend(stick,'self')
        end
        local mango=inventory('item_enchanted_mango')
        if mango and mana<110 and lost>99 and soon>.25 then
            if cfg.budgetTrace then print(fmt('V5_REFUEL %d %d %d %.1f %.1f %.1f %.1f',id,step,-1,missing,lost,hp,mana)) end
            return spend(mango,'self')
        end
    end
"""
gate="""            if cfg.ration and hp>.36 and (not foePoint or foe:GetHealth()>power*.95) then
                local cost=(a.GetManaCost and (bot.GetFriendlyMidTower and a:GetManaCost(max(0,a:GetLevel()-1)) or a:GetManaCost())) or 100
                local balance=mana-cost
                -- Fund a strong follow-up in this or the next wave, allowing a
                -- sustainable cast every ~20s. Forecast observed regeneration only.
                local projected=balance+refill*26
                local desired=(cfg.reserveMana or 1.48)*max(82,cost)
                local stress=max(0,min(1,(desired-projected)/max(65,cost)))
                local burden=stress*(cfg.manaTax or .30)
                if cs>=2 or (hit>0 and cs>0) then burden=burden*.16 end
                if cs==0 and hit>0 then burden=burden+.13 end
                utility=utility-burden
            end
"""
conserve="""        if cfg.ration and hp>.40 and fd<1340 and foe:GetHealth()/max(1,foe:GetMaxHealth())>.285 then
            if name=='windrunner' then
                local aimed=foe:GetAttackTarget()==bot
                if not aimed and (fd>315 or hp>.52) then return end
                if usable<170 and hp>.55 and fd>324 then return end
            elseif name=='ember_spirit' then
                if #enemy<2 and fd>253 and hp>.53 then return end
                if usable<140 and hp>.47 then return end
            elseif name~='nevermore' and usable<max(162,.53*bot:GetMaxMana()) then return end
        end
"""
def augment(src):
    k='local lastMode=0'
    s=edit(src,k,k+'\nlocal lastBudget,lastBalance,refill=-99,nil,1.65')
    k='    local function duelSpell()'
    s=edit(s,k,track+k+'\n'+conserve)
    k='    if t>stockAt and missing>88 and not unsafe(loc) then'
    s=edit(s,k,item+k)
    k='            if utility>top then'
    return edit(s,k,gate+k)
