"""Scale physical creep damage in forecasts only. Never scale a hero, tower or spell.
The caller checks that the actor is visible before invoking this helper."""
from scripts.race import edit
rate="""    local function rateDamage(src,x,flight)
        if not cfg.rateCreep or src:GetAttackRange()<=320 then return x end
        local nom=src:GetUnitName()
        if not nom or not (string.find(nom,'^npc_dota_creep_goodguys') or string.find(nom,'^npc_dota_creep_badguys')) then return x end
        if not string.find(nom,'ranged',1,true) then return x end
        local m=creepEstimate(name=='dragon_knight')
        local mult=1+(m-1)*cfg.rateCreep
        if cfg.projOnly and not flight then return x end
        if cfg.traceCreepRate then
            local k=nom..(flight and '_shot' or '_swing')
            if not hxDamageLogged[k] then
                print(fmt('V5_RATE %d %d %s %.2f %.2f %.5f',id,step,k,x,x*mult,mult))
                hxDamageLogged[k]=true
            end
        end
        return x*mult
    end
"""
def augment(s,src):
    assert 'cfg.rateCreep' not in s and 'function creepEstimate(' in src
    point='    local function forecast(u,sources,towers,eta)'
    s=edit(s,point,rate+point)
    a='local x=u:GetActualIncomingDamage(source:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)'
    s=edit(s,a,a+'\n                    x=rateDamage(source,x,false)')
    a='local x=u:GetActualIncomingDamage(caster:GetAttackDamage(),DAMAGE_TYPE_PHYSICAL)'
    s=edit(s,a,a+'\n                x=rateDamage(caster,x,true)')
    return src+'\nlocal hxDamageLogged={}\n'+s

# The collector uses two read-only projections for each eligible window.
# The main forecast never receives an override. Neither alternate affects actions.
measure="""                local function simulate(m)
                    local r,a,b,_,_,f,c,g=forecast(u,k==5 and own or enemy,k==5 and allies or threats,eta,m)
                    return fmt('%.3f %.3f %.3f %.3f %.3f %.3f',a,r,b,c,f,g)
                end
                print(fmt('V5_BOTH %d %d %d %s %s',id,step,m.uid,simulate(0),simulate(1)))
"""
def collect(s):
    assert 'V5_BOTH' not in s and 'V5_RACE' in s
    for old,new in [
        ('rateDamage(src,x,flight)','rateDamage(src,x,flight,gain)'),
        ('if not cfg.rateCreep or src:', 'if not (gain or cfg.rateCreep) or src:'),
        ('1+(m-1)*cfg.rateCreep','1+(m-1)*(gain or cfg.rateCreep)'),
        ('if cfg.projOnly and not flight','if not gain and cfg.projOnly and not flight'),
        ('if cfg.traceCreepRate then','if not gain and cfg.traceCreepRate then'),
        ('local function forecast(u,sources,towers,eta)','local function forecast(u,sources,towers,eta,gain)'),
        ('rateDamage(source,x,false)','rateDamage(source,x,false,gain)'),
        ('rateDamage(caster,x,true)','rateDamage(caster,x,true,gain)'),
        ('                contest=challenge(u,dmg)',measure+'                contest=challenge(u,dmg)')]:
        s=edit(s,old,new)
    return s
