"""Puck: decide on publicly visible projectiles or a channeled line, not a hero intent.
The ability goes into exactly the same delayed queue as every other action."""
from scripts.race import edit
observe="""    if name=='puck' and cfg.onePhase and not cfg.phaseLearned then
        local phase=bot:GetAbilityByName('puck_phase_shift')
        if exists(phase) and phase:GetLevel()>0 then
            cfg.skills={'puck_illusory_orb','puck_waning_rift','puck_phase_shift'}
            cfg.phaseLearned=true
        end
    end
    if cfg.traceRanks and (name=='puck' or name=='dragon_knight') and step%8==0 then
        local list=(name=='puck') and {'puck_illusory_orb','puck_waning_rift','puck_phase_shift','puck_dream_coil'}
            or {'dragon_knight_breathe_fire','dragon_knight_dragon_tail','dragon_knight_wyrms_wrath','dragon_knight_elder_dragon_form'}
        local ranks={}
        for _,key in ipairs(list) do
            local ab=bot:GetAbilityByName(key)
            ranks[#ranks+1]=tostring(exists(ab) and ab:GetLevel() or -1)
        end
        local signature=table.concat(ranks,' ')
        if sawRank~=signature then
            sawRank=signature
            print(fmt('V5_RANKS %d %d %d %s',id,step,bot:GetLevel(),signature))
        end
    end
"""
react="""    if cfg.onePhase and name=='puck' and visible(foe) then
        local a=bot:GetAbilityByName('puck_phase_shift')
        if exists(a) and a:GetLevel()>0 and not a:IsHidden() and a:IsFullyCastable() and
           not bot:IsSilenced() and castAt<=t then
            local when=4
            local bow=false
            local aligned=false
            if foe.IsChanneling and foe:IsChanneling() and fd>100 and fd<1300 then
                if t-phaseLatest>.21 then phaseFirst=t end
                phaseLatest=t
                local age=t-phaseFirst
                local point=foe:GetLocation()
                local alpha=foe:GetFacing()*math.pi/180
                local vx,vy=math.cos(alpha),math.sin(alpha)
                local along=(loc.x-point.x)*vx+(loc.y-point.y)*vy
                local perpendicular=(loc.y-point.y)*vx-(loc.x-point.x)*vy
                aligned=(along>52 and abs(perpendicular)<158)
                if aligned and age>(cfg.phaseChannel or .365) and age<.94 then
                    when=.97-age+along/3000
                    bow=when>=delay-.016 and when<.978
                end
            end
            if not bow and not aligned and foe:GetAttackRange()>350 and bot.GetIncomingTrackingProjectiles then
                local v=max(1,foe:GetAttackProjectileSpeed())
                for _,flight in ipairs(bot:GetIncomingTrackingProjectiles()) do
                    if flight.is_attack and flight.caster==foe then
                        local u=dist(flight.location,loc)/v
                        if u>=delay+.025 and u<.70 then when=min(when,u) end
                    end
                end
            end
            local gap=cfg.phaseSlack or .94
            local useful=bow or (not aligned and when<.70 and (soon>gap or hp<.38))
            if useful and t>=hold and (not best or hp<.28 or (bow and (hp<.52 or kind==6))) then
                if cfg.traceRanks then
                    print(fmt('V5_FADE %d %d %d %.3f %.1f %.3f %.2f %d',id,step,bit(bow),when,fd,hp,soon,kind))
                end
                if cfg.blinkAway and (bow or not cfg.channelOnly) then
                    hold=t+.405;castAt=t+.66;heldUnit=nil
                    return 9,{ability=a,mode='self',goal=Vector(loc.x,loc.y,loc.z)}
                end
            end
        end
    end
"""
def augment(src):
    k='local lastMode=0'
    s=edit(src,k,k+'\nlocal sawRank,phaseLatest,phaseFirst=nil,-100,-100')
    k='    local lvx,lvy=0,0'
    s=edit(s,k,observe+k)
    k='    if t<hold then return end\n-- Consumables'
    return edit(s,k,react+k)
