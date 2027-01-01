"""Save the best spell proposal when it turns into an actual delayed request.
No alternate outcomes are invented. The viewer can join intended low HP units
to their subsequent live contact/death records after a game finishes."""
def augment(src):
    def edit(k,v):
        nonlocal src
        assert src.count(k)==1,k
        src=src.replace(k,v)
    def before(k,v):edit(k,v+k)
    before('        local arm,top,method,dest,lock,expect,pokes,will,tech=',"""        local winningRecords=nil
""")
    before('            local hit=0',"""            local records=(cfg.castTrace and cfg.collect) and {} or nil
""")
    edit('local raw=forecast(v.u,own,allies,dt)','local raw,preS,postS,firstS,nS,airS=forecast(v.u,own,allies,dt)')
    before('                        if left>1 and left<=dmg*.995 then',"""                        if records and v.h<=290 then
                            local speed=min(520,sqrt((v.m.vx or 0)^2+(v.m.vy or 0)^2))
                            local swing=bit(v.u==best)
                            records[#records+1]=fmt('V5_AIM %d %d %s %d %.0f %.0f %.0f %.1f %.1f %.1f %.3f %.1f %.1f %.1f %.1f %.3f %d %.1f %.1f %.2f %d %d %d %.1f %.1f %.3f',
                                id,step,shape,v.m.uid,v.h,v.l.x,v.l.y,dmg,left,v.d,dt,preS,raw,postS,v.m.slope,firstS,nS,airS,speed,cd,swing,bit(v.range),hit,distance,v.d-range,ratio)
                        end
                        -- SPELL_CONFIDENCE
""")
    edit('            if utility>top then','            if utility>top then\n                winningRecords=records')
    before("            print(fmt('V5_MAGIC",'''            if winningRecords then
                for _,line in ipairs(winningRecords) do print(line) end
            end
''')
    return src
