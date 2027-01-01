"""Probe ordinary inventory availability and paid level-one movement skills.
No game rules or stock changes. All ability actions go through delayed execution."""
from scripts.race import edit
def augment(s):
    k='local lastMode=0'
    s=edit(s,k,k+'\nlocal startOrder,nextStart,blinked=-1,-1,false')
    k='    if recover or unsafe(loc) then return walk(home) end'
    add="""    if cfg.watchScroll and t<125 and (step%45==0 or step==17 or step==30) then
        local item=bot:GetItemInSlot(15)
        local origin
        if GetTower and GetTeam and TOWER_MID_1 then origin=GetTower(GetTeam(),TOWER_MID_1)
        elseif bot.GetFriendlyMidTower then origin=bot:GetFriendlyMidTower() end
        local key=exists(item) and item:GetName() or 'none'
        local charges=exists(item) and item:GetCurrentCharges() or -1
        local cd=exists(item) and item.GetCooldownTimeRemaining and item:GetCooldownTimeRemaining() or -1
        print(fmt('V5_SCROLL %d %.3f %s %.0f %.2f %d %d %d %.1f %.1f',id,t,key,charges,cd,bit(visible(origin)),
          bit(exists(item) and item:IsFullyCastable()),bit(exists(item) and item:IsHidden()),dist(loc,home),bot:GetMana()))
    end
    if cfg.sprint and t>2.14 and t<7 and t>=nextStart and not recover and #enemy==0 then
        local key=(name=='puck' and 'puck_illusory_orb') or (name=='windrunner' and 'windrunner_windrun') or nil
        if key and startOrder<0 and t<4.3 then
            local a=bot:GetAbilityByName(key)
            if exists(a) and a:GetLevel()>=1 and not a:IsHidden() and a:IsFullyCastable() then
                startOrder=t;nextStart=t+.54;hold=t+.40
                local mid=Vector(-204,-112,0)
                local rate=1150/max(1150,dist(loc,mid))
                local l=Vector(loc.x+(mid.x-loc.x)*rate,loc.y+(mid.y-loc.y)*rate,loc.z)
                print(fmt('V5_SPRINT %d %.4f %s %.1f %.1f',id,t,key,l.x,l.y))
                return 9,{goal=l,ability=a,mode=(name=='puck' and 'point' or 'self')}
            end
        end
        if name=='puck' and startOrder>0 and not blinked and t-startOrder>(cfg.jaunt or 1.53) and t-startOrder<2.45 then
            local a=bot:GetAbilityByName('puck_ethereal_jaunt')
            if exists(a) and not a:IsHidden() and a:IsFullyCastable() then
                print(fmt('V5_SPRINT %d %.4f %s %.1f %.1f',id,t,'puck_ethereal_jaunt',loc.x,loc.y))
                blinked=true;hold=t+.28
                return 9,{goal=loc,ability=a,mode='self'}
            elseif cfg.watchScroll then
                print(fmt('V5_JAUNT %d %.4f %d %d %d',id,t,bit(exists(a)),bit(exists(a) and not a:IsHidden()),bit(exists(a) and a:IsFullyCastable())))
            end
        end
    end
"""
    return edit(s,k,k+'\n'+add)
