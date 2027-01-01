"""Read only a visible orientation and public channel status, no target or order oracle.
Move normally through the 8-tick queue to evade a likely straight-line hit."""
from scripts.race import edit
def augment(s):
    s=edit(s,'local lastMode=0','local lastMode=0\nlocal evasionAt,channelAt,channelLast=-99,-1,-99')
    marker='    local function consider(u,k)'
    s=edit(s,marker,"""    local canDodge=nil
    local evasive=false
    if visible(foe) and fd<1300 then
        if foe.HasModifier then
            evasive=foe:HasModifier('modifier_windrunner_windrun')
        end
        if foe.IsChanneling and foe:IsChanneling() and foe.GetFacing then
            if t-channelLast>.31 then channelAt=t end
            channelLast=t
            local p=foe:GetLocation()
            local face=foe:GetFacing()*math.pi/180
            local vx,vy=math.cos(face),math.sin(face)
            local along=(loc.x-p.x)*vx+(loc.y-p.y)*vy
            local lateral=(loc.y-p.y)*vx-(loc.x-p.x)*vy
            if cfg.sidestepTrace then
                print(fmt('V5_AIMLINE %d %d %.1f %.1f %.2f %.3f %d',id,step,along,lateral,t-channelAt,hold-t,bit(evasive)))
            end
            if along>68 and abs(lateral)<(cfg.aimWidth or 165) and t>evasionAt and t-channelAt<.74 then
                local sign=lateral<0 and -1 or 1
                if abs(lateral)<28 then sign=(home.x-loc.x)*(-vy)+(home.y-loc.y)*vx>=0 and 1 or -1 end
                local shift=sign*((cfg.shift or 258)-math.min(abs(lateral),127))
                local point=Vector(loc.x-vy*shift,loc.y+vx*shift,loc.z)
                if not unsafe(point) and not unsafe(loc) and not targetMe then
                    canDodge={point,along,lateral,shift}
                end
            end
        end
    end
"""+marker)
    marker='    if t<hold then return end\n-- Consumables'
    s=edit(s,marker,"""    if cfg.sidestep and canDodge and t>=hold and not recover and
        (not best or kind==6 or hp<(cfg.dodgeCritical or .53)) then
        local point=canDodge[1]
        evasionAt=t+1.38
        hold=t+min(.74,max(.40,abs(canDodge[4])/ms-.075))
        heldUnit=nil
        print(fmt('V5_DODGE %d %d %.1f %.1f %.1f %.2f %d %.2f',id,step,canDodge[2],canDodge[3],canDodge[4],hp,kind,soon))
        return 3,{walk=true,goal=point}
    end
"""+marker)
    k='        if cd<.32 and fd<=range+stepIn and soon>'
    s=edit(s,k,"""        if cfg.sidestepTrace and evasive and cd<.32 and fd<=range+stepIn and soon>(cfg.trade or 1.34) and safe and not nearTower and hp>.26 then
            print(fmt('V5_EVADE %d %d %.1f',id,step,fd))
        end
        if (not cfg.holdEvasion or not evasive) and cd<.32 and fd<=range+stepIn and soon>""")
    return s
