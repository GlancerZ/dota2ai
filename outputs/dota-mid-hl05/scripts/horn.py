"""Use the actual starting TP, at the cost of its charge and mana.
No map state or positions are copied from the postgame observer."""
from scripts.race import edit
def augment(src):
    key='    if cfg.tp~=false and t>45 and t>nextTP and dist(loc,home)<1090 and not recover'
    s=edit(src,key,"""    local starting=cfg.hornScroll and t>=2.17 and t<4.05
    if ((cfg.tp~=false and t>45) or starting) and t>nextTP and dist(loc,home)<1090 and not recover""")
    s=edit(s,'    -- Spend a real scroll only after returning to the fountain or respawning.',
           '    -- Spend a real scroll when starting near the fountain or after returning.')
    key='    if recover or unsafe(loc) then return walk(home) end'
    return edit(s,key,key+"""
    if cfg.hornScroll and t>=4.4 and t<20 and #enemy==0 and not targetMe then
        local base=Vector(-198,-118,0)
        local radius=dist(loc,base)
        if radius<3250 then
            -- Slow the friendly wave with normal movement only, when requested.
            -- Release the runner early enough to avoid the tier-one tower.
            if cfg.screen and t<(cfg.screenUntil or 15.35) and radius>950 and fd>930 then
                local first,travel=nil,9999
                for _,unit in ipairs(own) do
                    if visible(unit) and unit:GetAttackRange()<320 then
                        local q=unit:GetLocation()
                        local distance=dist(q,base)
                        if distance<travel then first=q;travel=distance end
                    end
                end
                if first and travel>radius-62 and travel<radius+648 then
                    local lead=(cfg.frontGap or 112)
                    local point=Vector(first.x+(base.x-first.x)*lead/max(1,travel),
                                       first.y+(base.y-first.y)*lead/max(1,travel),first.z)
                    if step%4==0 then print(fmt('V5_SCREEN %d %d %.1f %.1f',id,step,travel-radius,radius)) end
                    if dist(loc,point)>38 and not unsafe(point) then return walk(point) end
                    return
                end
                if not first or travel>=radius+648 then return end
            end
            local q=behind(base,ranged and 519 or 399)
            if dist(loc,q)>77 and not unsafe(q) then return walk(q) end
            return
        end
    end""")
