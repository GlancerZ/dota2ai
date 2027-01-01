"""Observe individual visible creep and tower attacks, recorded without changing a decision.
Only the training observer finds matching entity indices, never the bot."""
from scripts.race import edit
fields='step uid k x y hp eta sx sy sh type range gap age period point flight cycle activity lock damage'.split()
observe="""                    if cfg.cycleTrace and visit and u:GetHealth()<=232 then
                        local cycle=source.GetAnimCycle and source:GetAnimCycle() or -1
                        local act=source.GetAnimActivity and source:GetAnimActivity() or -1
                        local a=source:GetLocation()
                        local b=u:GetLocation()
                        print(fmt('V5_PULSE %d %d %d %d %.1f %.1f %d %.4f %.1f %.1f %d %d %.0f %.1f %.4f %.4f %.4f %.4f %.4f %d %.4f %.3f',
                            id,step,visit.uid,sources==own and 5 or 6,b.x,b.y,u:GetHealth(),eta,a.x,a.y,source:GetHealth(),
                            structure and 2 or r>320 and 1 or 0,r,d,now-source:GetLastAttackTime(),period0,source:GetAttackPoint(),f,
                            cycle,act,lockAge,x))
                    end
"""
track="""            if visible(source) then
                local target=source:GetAttackTarget()
                local event=trace[source]
                if not event or event.unit~=target or t-event.t>.15 then
                    event={unit=target,t=t,start=t}
                    trace[source]=event
                end
                event.t=t
            end
"""
def augment(s):
    assert 'cfg.cycleTrace' not in s
    s=edit(s,'local function forecast(u,sources,towers,eta)','''local function forecast(u,sources,towers,eta,visit)''')
    s=edit(s,'local function decide(mode,bot,name,id,t,home,goal,gap)','''local trace=setmetatable({},{__mode='k'})
local function decide(mode,bot,name,id,t,home,goal,gap)
    if gap or not bot:IsAlive() then trace=setmetatable({},{__mode='k'}) end''')
    s=edit(s,'        local function add(source)\n','        local function add(source,structure)\n'+track)
    s=edit(s,'                    attackers=attackers+1','                    local lockAge=t-trace[source].start\n'+observe+'                    attackers=attackers+1')
    s=edit(s,'in ipairs(towers) do add(source) end','in ipairs(towers) do add(source,true) end')
    s=edit(s,'airLate=forecast(u,k==5 and own or enemy,k==5 and allies or threats,eta)','airLate=forecast(u,k==5 and own or enemy,k==5 and allies or threats,eta,m)')
    return s
def observer(s):
    s=edit(s,'if creep(u) and u:IsAlive() and u:GetHealth()<=290 then','if creep(u) and u:IsAlive() then')
    # Log the unmodified damage-filter entry only. Apply no effects.
    return edit(s,"            local p=player(a)\n            if p>=0 then\n                log('OB_DAMAGE", """            local p=player(a)
            if a and not a:IsNull() and (creep(a) or (a.IsTower and a:IsTower())) then
                local q=a:GetAbsOrigin()
                log('OB_MOB -1 %.5f %d %d %d %d %.2f %.0f %.0f',clock(),v:entindex(),v:GetTeamNumber(),a:entindex(),v:GetHealth(),e.damage,q.x,q.y)
            end
            if p>=0 then
                log('OB_DAMAGE""")
