"""Estimate a visible ranged creep's impact time.
Only the Dragon Knight adapter needs a proxy for flights. Keep the shooter
and its target in continuous local vision from before release. Never try to
read engine projectile state or infer hidden units."""
from scripts.race import edit
guard="""local hxLocked=setmetatable({},{__mode='k'})
local function observeBow(source,target,t)
    local old=hxLocked[source]
    if not old or old.unit~=target or t-old.seen>.15 or t<old.seen then
        old={unit=target,start=t}
        hxLocked[source]=old
    end
    old.seen=t
    return t-old.start
end
"""
track="""    if cfg.echoBow and name=='dragon_knight' then
        if gap then hxLocked=setmetatable({},{__mode='k'}) end
        for _,line in ipairs({own,enemy}) do
            for _,r in ipairs(line) do
                if visible(r) and r:GetAttackRange()>320 then
                    local victim=r:GetAttackTarget()
                    if visible(victim) then observeBow(r,victim,t) end
                end
            end
        end
    end
"""
correction="""                    if r>320 and (cfg.echoBow or cfg.bowClock) then
                        local unitName=source:GetUnitName()
                        if unitName and string.find(unitName,'^npc_dota_creep_') and string.find(unitName,'ranged',1,true) then
                            local age=now-source:GetLastAttackTime()
                            local left=f-age
                            local delta,confidence,prior=hxBowEstimate(d,left)
                            if cfg.echoBow and name=='dragon_knight' and age>=0 and left>0 and
                               left<.8 and confidence>.08 then
                                local event=hxLocked[source]
                                if event and event.unit==u and event.seen==t and event.start<=t-age-.003 then
                                    local credit=cfg.echoBow*x*confidence
                                    mark(prior,credit)
                                    if prior<=eta then air=air+credit end
                                    if prior<=eta+4/30 then airLate=airLate+credit end
                                    if cfg.echoTrace and eta>=prior and not traceArrow then
                                        print(fmt('V5_ECHO %d %d %.4f %.4f %.4f %.4f %.2f %.3f',id,step,
                                             age,t-event.start,left,prior,credit,confidence))
                                        traceArrow=true
                                    end
                                end
                            end
                            if cfg.bowClock and age>=0 and age<=period0+.055 then
                                local change=math.min(f-.006,cfg.bowClock*delta)
                                if change>.001 then
                                    if cfg.echoTrace and not traceShift and release+f>eta and release+f-change<=eta then
                                        print(fmt('V5_QUICK %d %d %.3f %.4f %.4f %.4f',id,step,d,release+f,change,eta))
                                        traceShift=true
                                    end
                                    f=f-change
                                end
                            end
                        end
                    end
"""
def augment(s,table):
    assert 'hxBowEstimate' in table and 'cfg.bowClock' not in s
    pos='    local function forecast(u,sources,towers,eta)'
    s=edit(s,pos,track+'    local traceArrow,traceShift=false,false\n'+pos)
    point='                    attackers=attackers+1'
    s=edit(s,point,correction+point)
    return guard+table+'\n'+s
def test():
    from verify import LuaRuntime
    vm=LuaRuntime()
    vm.execute(guard+"""
    local a,u,v={},{},{}
    assert(observeBow(a,u,0)==0)
    assert(observeBow(a,u,.134)==.134)
    assert(observeBow(a,u,.278)==.278)
    assert(observeBow(a,v,.30)==0)
    assert(observeBow(a,v,.48)==0)
    assert(observeBow(a,v,.1)==0)
    """)
