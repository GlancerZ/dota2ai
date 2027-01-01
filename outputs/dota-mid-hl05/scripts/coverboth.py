"""A single move between swings should keep the next enemy creep reachable
while bringing a threatened ally into deny range. The actor only evaluates
visible units. Retreat, the tower, casts and already selected attacks win."""
from scripts.race import edit
helper="""local function twoTargets(here,old,foe,creep,ally,reach,speed,margin,rival,buffer,soon,aggressive,soft)
    local function apart(a,b)
        return math.sqrt((a.x-b.x)^2+(a.y-b.y)^2)
    end
    local span=apart(creep,ally)
    if span<54 or span>2*(reach+180) then return end
    local oldFriend=apart(old,ally)
    if oldFriend<reach+margin-68 then return end
    local prior=apart(old,creep)
    local nearest=math.max(62,math.min(reach-.12*speed,span*.4))
    local limit=reach+math.min(96,math.max(0,soon-.30)*.41*speed)
    local bias=aggressive and .62 or .46
    local ratio=math.min(.90,math.max(bias,nearest/span))
    ratio=math.min(ratio,limit/span)
    local q=Vector(creep.x+ratio*(ally.x-creep.x),creep.y+ratio*(ally.y-creep.y),creep.z)
    -- Preserve some of the existing retreat component when both targets are in range.
    local maxExtra=math.min(.55,math.max(0,(reach-apart(q,ally)+15)/(apart(q,old)+1)))
    local s=Vector(q.x+maxExtra*(old.x-q.x),q.y+maxExtra*(old.y-q.y),creep.z)
    local closer=oldFriend-apart(s,ally)
    local goal=apart(s,creep)
    local travel=apart(s,here)
    if closer<margin or travel<67 or travel>680 or goal>limit+24 or
       goal>math.max(reach+35,prior+36) then return end
    local risk=0
    if foe then
        local nextGap=apart(s,foe)
        local current=apart(here,foe)
        if nextGap<math.min(current+1,buffer) and (soft or not aggressive or current-nextGap>77) then return end
        if nextGap<rival-50 and nextGap<current and soft then return end
        risk=math.max(0,math.min(current,rival+80)-nextGap)
    end
    local value=math.min(330,closer)+.35*math.min(prior-goal,215)-.12*travel-.85*risk
    return s,value,closer,prior-goal
end
"""
decision="""    if cfg.shareReach and not ranged and t>=walkAt and hp>(cfg.pairHp or .5) and
       soon>.24 and soon<3.35 and not targetMe and not retreating and not exposed and
       not danger and not focusFire and threatened==0 and friend>0 and visible(focus) then
        local point=visible(foe) and foe:GetLocation() or nil
        local careful=hp<.69 or friend<2
        local buffer=math.max(204,botRange+(careful and 28 or -68))
        local spot,gain,unit,advance,cost=nil,28,nil,0,0
        for _,a in ipairs(own) do
            if visible(a) and not a:IsInvulnerable() then
                local life=a:GetHealth()
                local clocks=memo[a]
                local slope=(clocks and clocks.slope) or 0
                if life<=(cfg.pairLife or 281) and (slope>13 or life<122) then
                    local s,v,improve,lost=twoTargets(loc,stand,point,target,a:GetLocation(),range,ms,
                        cfg.shareReach,botRange,buffer,soon,cfg.pairBold,careful)
                    if s and not unsafe(s) and (not IsLocationPassable or IsLocationPassable(s)) then
                        v=v+math.min(80,slope)-.14*life
                        if v>gain then
                            spot=s;gain=v;unit=a;advance=improve;cost=lost
                        end
                    end
                end
            end
        end
        if spot then
            if cfg.tracePair then
                print(fmt('V5_TWINS %d %d %d %d %.1f %.1f %.3f %.3f %.3f %d',id,step,
                  stampUnit(focus).uid,stampUnit(unit).uid,advance,cost,soon,hp,gain,unit:GetHealth()))
            end
            stand=spot
        end
    end
"""
def augment(s):
    anchor='    if unsafe(stand) then return walk(behind(loc,180)) end'
    assert 'cfg.shareReach' not in s
    return helper+edit(s,anchor,decision+anchor)
def test():
    from verify import LuaRuntime
    vm=LuaRuntime()
    vm.execute('function Vector(x,y,z) return {x=x,y=y,z=z} end\n'+helper+"""
    local function attempt(enemy,ally,soon)
        return twoTargets(Vector(-420,60,0),Vector(-330,-70,0),enemy,Vector(0,0,0),ally,150,300,65,490,520,soon,false,true)
    end
    local s,v,cost,improve=attempt(Vector(950,0,0),Vector(-50,168,0),.75)
    assert(s and v>0 and cost>65 and improve>-40)
    assert(not attempt(Vector(0,0,0),Vector(-50,168,0),.75))
    assert(not attempt(nil,Vector(950,0,0),1.0))
    assert(not attempt(nil,Vector(12,1,0),1.0))
    assert(not attempt(nil,Vector(-320,-125,0),1.0))
    """)
