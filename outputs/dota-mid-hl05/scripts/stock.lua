-- Consumables are purchased with actual starting gold and used through the ordinary delayed queue.
    local function inventory(key)
        if not bot.GetItemInSlot then return nil end
        for i=0,5 do
            local a=bot:GetItemInSlot(i)
            if exists(a) and a:GetName()==key and a:IsFullyCastable() then return a end
        end
    end
    local function spend(a,style,tree)
        local key=a:GetName()
        hold=t+(style=='tree' and .58 or .17)
        stockAt=t+.68
        print(fmt('V5_ITEM %d %d %s %.2f %d %.1f',id,step,key,hp,bot:GetHealth(),fd))
        if style=='entity' then return 9,{u=bot,goal=loc,ability=a,mode='entity'} end
        if style=='tree' then return 9,{ability=a,mode='tree',tree=tree} end
        return 9,{ability=a,mode='self'}
    end
    local missing=bot:GetMaxHealth()-bot:GetHealth()
    if t>stockAt and missing>88 and not unsafe(loc) then
        local fire=inventory('item_faerie_fire')
        if fire and (hp<.31 or hp<(cfg.fire or .48) and not best and fd<815) then
            return spend(fire,'self')
        end
        local salve=inventory('item_flask')
        if salve and missing>(cfg.salve or 332) and (not best or hp<.36) and t>regenUntil then
            if fd>680 or (hp<.29 and fd>525) then
                regenUntil=t+8.3
                recover=false
                return spend(salve,'entity')
            end
            if hp<.43 and fd<680 then return walk(behind(loc,360)) end
        end
        if t>eatUntil and missing>132 and (not best or hp<.30) and bot.GetNearbyTrees and GetTreeLocation then
            local item=inventory('item_tango')
            if item then
                local candidate,near=nil,620
                for _,tree in ipairs(bot:GetNearbyTrees(525)) do
                    local l=GetTreeLocation(tree)
                    if l and not unsafe(l) then
                        local size=dist(loc,l)
                        if fd<1700 and dist(l,foe:GetLocation())<fd-70 then size=size+310 end
                        if size<near then candidate=tree;near=size end
                    end
                end
                if candidate and (soon>.54 or hp<.43 or near<210) then
                    eatUntil=t+15.4
                    return spend(item,'tree',candidate)
                end
            end
        end
    end
    if t<regenUntil then
        if hp>.78 then regenUntil=-1
        elseif fd<690 and not best then return walk(behind(loc,250)) end
    end
