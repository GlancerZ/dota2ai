"""Lateral excursions when the hero is free. A movement is scored against
the original target distance and high-priority attack safety. Enemies are visible only."""
from scripts.race import edit
path="""    if cfg.arcStep and cfg.arcStep>0 and visible(focus) and not retreating and not danger and
        t>=walkAt and hp>(cfg.arcHp or .34) and not unsafe(stand) then
        local h=focus:GetHealth()
        local band=h<=80 and 1 or h<=145 and 2 or h<=245 and 3 or 4
        local tableRow=(ranged and arcGuide.ranged or arcGuide.melee)
        local radius=max(91,dist(target,stand))
        local gap=dist(target,loc)
        local window=(soon>(cfg.arcGap or .70) or (cd>.43 and soon>.19))
        if window and gap<range+455 and radius<(ranged and 820 or 647) then
            local scale=max(1,dist(home,target))
            local dx,dy=(home.x-target.x)/scale,(home.y-target.y)/scale
            local px,py=-dy,dx
            local across=(loc.x-target.x)*px+(loc.y-target.y)*py
            local flow=lvx*px+lvy*py
            local edge=min(tableRow.edge[band]*cfg.arcStep,radius*.78)
            if abs(across)>edge+99 and soon<1.2 then edge=min(abs(across),radius*.82) end
            local side=arcSide
            if side==0 or t-arcTurn>5.0 then
                if abs(flow)>60 then side=flow>0 and 1 or -1
                elseif fd<1180 then
                    local p=foe:GetLocation()
                    side=((p.x-target.x)*px+(p.y-target.y)*py)>across and -1 or 1
                else side=across>0 and 1 or -1 end
                arcTurn=t
            end
            if across*side>edge-39 and t-arcTurn>(cfg.arcPause or .99) then
                side=-side;arcTurn=t
            end
            local drift=tableRow.rate*cfg.arcStep*(cfg.arcStride or 2.48)
            local lateral=max(-edge,min(edge,across+side*drift))
            local axial=sqrt(max(0,radius*radius-lateral*lateral))
            local q=Vector(target.x+axial*dx+lateral*px,target.y+axial*dy+lateral*py,target.z)
            local exposed=fd<1300 and dist(q,foe:GetLocation())<min(fd-67,botRange+37)
            if not exposed and not unsafe(q) and (not IsLocationPassable or IsLocationPassable(q))
                and (soon>.81 or dist(q,target)<range+20) then
                arcSide=side;stand=q
                if cfg.arcTrace then print(fmt('V5_CIRCLE %d %d %d %d %.1f %.1f %.1f %.1f %.2f',
                    id,step,stampUnit(focus).uid,side,across,lateral,dist(loc,q),gap,soon)) end
            end
        end
    end
"""
def augment(s,guide):
    k='local lastMode=0'
    s=edit(s,k,k+'\nlocal arcSide,arcTurn=0,-99\nlocal arcGuide='+guide)
    k='    if unsafe(stand) then return walk(behind(loc,180)) end'
    return edit(s,k,path+k)
