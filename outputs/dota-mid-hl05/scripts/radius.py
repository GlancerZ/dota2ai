"""Choose a reachable, safer point closer to the next contest. Only affects
a movement the hero was free to make. Recompute timing from the actual next state."""
from scripts.race import edit
helper="""local function closerSpot(destination,loc,focus,foe,range,projectile,current,buffer,seconds,front,guarded)
    local r=math.max(195,math.min(range-63,seconds*projectile))
    local dx=destination.x-focus.x
    local dy=destination.y-focus.y
    local length=math.sqrt(dx*dx+dy*dy)
    if length<r+42 or current<r-97 then return nil end
    local x=focus.x+dx*r/length
    local y=focus.y+dy*r/length
    if foe and (x-foe.x)^2+(y-foe.y)^2<buffer*buffer then return nil end
    if front or guarded or (x-loc.x)^2+(y-loc.y)^2>615*615 then return nil end
    return Vector(x,y,focus.z)
end
"""
policy="""    if cfg.shortFlight and ranged and visible(focus) and soon>.18 and soon<(cfg.positionWindow or 3.22)
       and not retreating and not exposed and not danger and friend>0 and threatened==0 and
       hp>(cfg.positionHealth or .55) and not focusFire and t>=walkAt then
        local current=dist(loc,target)
        local enemyPoint=visible(foe) and foe:GetLocation() or nil
        local soft=hp>.79 and friend>1 and not nearTower
        local safeGap=max(range-(cfg.standoff or 96)+18,botRange+(soft and -61 or 26),330)
        local spot=closerSpot(stand,loc,target,enemyPoint,range,proj,current,safeGap,
                              cfg.shortFlight,front>0,targetMe or (nearTower and not tanking))
        if spot and not unsafe(spot) and (not IsLocationPassable or IsLocationPassable(spot)) then
            if cfg.radiusTrace and dist(loc,spot)>83 then
                print(fmt('V5_CLOSE %d %d %d %.1f %.1f %.1f %.1f %.3f %.2f',id,step,stampUnit(focus).uid,
                     current,dist(stand,target),dist(spot,target),fd,soon,hp))
            end
            stand=spot
        end
    end
"""
def augment(s):
    marker='    if unsafe(stand) then return walk(behind(loc,180)) end'
    return helper+edit(s,marker,policy+marker)
def test():
    from verify import LuaRuntime
    vm=LuaRuntime()
    vm.execute('function Vector(x,y,z)return {x=x,y=y,z=z} end\n'+helper+"""
    local here=Vector(-520,20,0)
    local target=Vector(0,0,0)
    local normal=Vector(-433,0,0)
    local function test(hero,locked,risk)
        return closerSpot(normal,here,target,hero,550,900,520,466,.28,locked,risk)
    end
    local free=test(Vector(470,120,0),false,false)
    assert(math.abs(free.x+252)<.001)
    assert(test(nil,false,false))
    assert(not test(Vector(140,12,0),false,false))
    assert(not test(nil,true,false) and not test(nil,false,true))
    assert(not closerSpot(target,here,target,nil,550,900,520,466,.27,false,false))
    """)
