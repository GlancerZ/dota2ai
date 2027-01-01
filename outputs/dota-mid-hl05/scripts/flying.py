"""Judge if a delayed command would arrive after a visible spell has finished a creep.
Use only local estimates and the casting player's current cooldown. No confirmed hits
or external events are passed to the player. Compatible with optional aim diagnostics."""
from scripts.race import edit
decide="""local function covered(v,t,h,hit,remaining,speed,stationary)
    if not v or t>=v.when or t-v.born<.259 or v.when>t+hit+.02 then return false end
    if not v.ability.GetCooldownTimeRemaining or v.ability:GetCooldownTimeRemaining()<=0 then return false end
    -- A large recent drop can mean that a faster-than-predicted spell hit already.
    if h<v.h-.70*v.power or speed>115 or not stationary then return false end
    local left=h-.77*remaining
    return h<=.964*v.power or (remaining>0 and left<=.90*v.power)
end
"""
def augment(src):
    s=edit(src,'local memo,serial={},0',decide+'local memo,serial={},0')
    key='        local arm,top,method,dest,lock,expect,pokes,will,tech='
    s=edit(s,key,'        local selectedFlight=nil\n'+key)
    s=edit(s,"            local hit=0","            local spellFlight={}\n            local hit=0")
    key='                        if left>1 and left<=dmg*.995 then'
    s=edit(s,key,key+"""
                            if cfg.spellFlight and dt>pause then
                                spellFlight[#spellFlight+1]={m=v.m,h=v.h,power=dmg,born=t,when=t+dt,
                                   x=v.l.x,y=v.l.y,ability=a,tech=shape}
                            end""")
    s=edit(s,'            if utility>top then','            if utility>top then\n                selectedFlight=spellFlight')
    key="            print(fmt('V5_MAGIC"
    s=edit(s,key,"""            if selectedFlight then
                for _,v in ipairs(selectedFlight) do v.m.spellPending=v end
            end
"""+key)
    key="        local w=cfg.physics or .76"
    s=edit(s,key,"""        if cfg.spellFlight and k==5 and m.spellPending then
            local pending=m.spellPending
            if pending.when<=t then
                m.spellPending=nil
            elseif t>=hold then
                local waiting=forecast(u,own,allies,pending.when-t)
                local move=sqrt((m.vx or 0)^2+(m.vy or 0)^2)
                local still=(p.x-pending.x)^2+(p.y-pending.y)^2<65^2
                if covered(pending,t,h,eta,waiting,move,still) then
                    if cfg.collect and not pending.logged then
                        pending.logged=true
                        print(fmt('V5_BEAM %d %d %d %s %.0f %.2f %.2f %.3f %.3f',id,step,m.uid,pending.tech,h,pending.power,waiting,pending.when-t,eta))
                    end
                    return
                end
            end
        end
"""+key)
    return s
def test():
    from verify import LuaRuntime
    vm=LuaRuntime()
    call=vm.execute(decide+"""
    return function(time,hp,cool,moving,wait,offset)
        local a={GetCooldownTimeRemaining=function() return cool end}
        local v={h=170,power=140,when=1,born=0,ability=a}
        return covered(v,time,hp,offset or .73,wait,moving,true)
    end""")
    assert call(.45,130,5,0,0)
    assert call(.45,156,5,0,46)
    assert not call(.45,156,5,0,10)
    assert not call(.45,130,0,0,0)
    assert not call(.45,130,3,195,0)
    assert not call(.45,55,3,0,0)
    assert not call(.45,130,3,0,0,.33)
    assert not call(1.01,130,3,0,0)
