    -- Index by the target's observed health, not game time. Use the table as
    -- a soft location preference only. Aggravated creeps and retreat override it.
    if focus and visible(focus) and not retreating and not targetMe and hp>.23 then
        local q=focus:GetLocation()
        local h=focus:GetHealth()
        local b=(h<=80 and 1 or h<=145 and 2 or h<=245 and 3 or 4)
        local group=ranged and strideR or strideM
        local x=group[b]
        local ur=cfg.mix or .79
        local radius=max(85,range+x[1])
        if b==4 then radius=min(radius,ranged and range-60 or 475) end
        if soon<.32 then radius=min(radius,range*(ranged and .70 or .76))
        elseif soon<.96 then radius=min(radius,range+35) end
        if front>0 and hp<.6 then radius=radius+(cfg.spaceHP or 60) end
        if fd<450 and ranged and soon>.64 then radius=max(radius,range-40) end
        if exposed and hp<.56 then ur=ur*.35 end
        local u=dist(q,home)
        local vx,vy=(home.x-q.x)/max(1,u),(home.y-q.y)/max(1,u)
        local lat=(cfg.sideways or .60)*min(x[2],.85*radius)
        if focus~=anchor or t>rotateAt then
            local delta=(loc.y-q.y)*vx-(loc.x-q.x)*vy
            if fd<780 then
                local e=foe:GetLocation()
                local threat=(e.y-q.y)*vx-(e.x-q.x)*vy
                if abs(threat)>78 and abs(delta)<100 then delta=-threat end
            end
            if abs(delta)>32 then flank=delta>0 and 1 or -1 end
            anchor=focus;rotateAt=t+1.6
        end
        lat=flank*lat
        local radial=sqrt(max(0,radius*radius-lat*lat))
        local aim=Vector(q.x+radial*vx-lat*vy,q.y+radial*vy+lat*vx,q.z)
        if not unsafe(aim) then
            stand=Vector(stand.x*(1-ur)+ur*aim.x,stand.y*(1-ur)+ur*aim.y,stand.z)
        end
    end

