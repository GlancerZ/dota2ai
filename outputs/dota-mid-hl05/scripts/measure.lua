    if cfg.collect and t>=30 and t<150 and loc.x*loc.x+loc.y*loc.y<2100*2100 and #enemy>0 then
        local near,low,d,x,y=1e6,1e6,1e6,0,0
        for _,u in ipairs(enemy) do
            if visible(u) then
                local p=u:GetLocation()
                local dst=dist(loc,p)
                near=min(near,dst)
                local h=u:GetHealth()
                if h<low or (h==low and dst<d) then
                    low=h;d=dst;x=p.x-loc.x;y=p.y-loc.y
                end
            end
        end
        if d<1400 then
            print(fmt('V5_GEOM %d %d %.0f %.0f %.0f %.0f %.0f %.0f %.3f',id,step,near,low,d,range,x,y,hp))
        end
    end

