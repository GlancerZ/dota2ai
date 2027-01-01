"""Inject a separate causal decision branch into the frozen v9 bot template."""
from pathlib import Path
def patch(text,program=None):
    def replace(before,after):
        nonlocal text
        assert text.count(before)==1,before
        text=text.replace(before,after)
    # Freeze the original template. Reject missing or invalid ranges in this generated copy.
    replace("if not cap or not enemy or enemy.d>cap[3] or not bot.GetAbilityByName then return end",
        """if not cap or not enemy or type(enemy.d)~="number" or type(cap[3])~="number" then return end
    if not (enemy.d>=0 and enemy.d<=cap[3]) or not bot.GetAbilityByName then return end""")
    replace('if kind==2 or kind==3 then bot:Action_AttackMove(a.goal)', '''if a.stop then bot:Action_ClearActions(true)
        elseif a.walk then bot:Action_MoveToLocation(a.goal)
        elseif kind==2 or kind==3 then bot:Action_AttackMove(a.goal)''')
    replace('bot:Action_AttackUnit(a.u,false)','bot:Action_AttackUnit(a.u,a.once or false)')
    replace('duplicate=t-previous.executed<.8 and dist(previous.request.goal,a.goal)<1.', 'duplicate=previous.request.stop==a.stop and t-previous.executed<.8 and dist(previous.request.goal,a.goal)<1.')
    replace('local function endGame(bot,now,state)',(program if program is not None else Path(__file__).with_name('policy.lua').read_text())+'\nlocal function endGame(bot,now,state)')
    replace('net=newHybrid(team==2 and HOME_MODEL or AWAY_MODEL)', '''if string.sub(CONFIG.policy[team],1,2)~='hl' and CONFIG.policy[team]~='idle' then
            net=newHybrid(team==2 and HOME_MODEL or AWAY_MODEL)
        end''')
    replace('local scores,value=net(kinds,x,hero,reset)', '''if not net then
        local k,v=decide(CONFIG.policy[team],bot,name,id,t,home,moves[3] and moves[3].goal,gap)
        if k then
            queue[#queue+1]={time=t,tick=tick,sec=sec,kind=k,request=v}
            assert(#queue<=3)
        end
        occupied=occupied+1
        return
    end
    local scores,value=net(kinds,x,hero,reset)''')
    # Only the lane50 opponent needs the expensive network feature vectors.
    replace("local middle=along(p,other)", """if CONFIG.policy[side]=='hl3' then
            return {},{},ready(bot) and {[3]={goal=goal}} or {},{}
        end
        local middle=along(p,other)""")
    # Prioritize the dragon form once it becomes available.
    replace("local ability=pref and bot:GetAbilityByName(pref[1])","""local ability=pref and bot:GetAbilityByName(pref[1])
            if heroName=='dragon_knight' then
                local ult=bot:GetAbilityByName('dragon_knight_elder_dragon_form')
                if permitted(bot,ult) then ability=ult end
            end""")
    replace("        if t<nextCheck or not bot:IsAlive() then return end","""        if t<nextCheck or not bot:IsAlive() then return end
        local cfg=PROFILE[id] or {}
        local opening=cfg.opening or opening""")
    replace("nextCheck=t+.6","nextCheck=t+(cfg.rate or .6)")
    replace("local pref=CONFIG.casts[heroName]", """local pref=CONFIG.casts[heroName]
            if cfg.skills then
                for _,key in ipairs(cfg.skills) do
                    local item=bot:GetAbilityByName(key)
                    if permitted(bot,item) then
                        q={t=t,name=key,ability=item}
                        return
                    end
                end
            end""")
    replace("if a.mode=='point' then bot:Action_UseAbilityOnLocation(a.ability,a.goal)", """if a.mode=='tree' then bot:Action_UseAbilityOnTree(a.ability,a.tree)
            elseif a.mode=='point' then bot:Action_UseAbilityOnLocation(a.ability,a.goal)""")
    return text
