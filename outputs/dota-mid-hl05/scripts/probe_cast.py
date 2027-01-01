"""Randomize the last step of an otherwise ordinary spell decision during training.
Sample no more than one opportunity per 6.4s. The actor sees only the current spell
choice, public positions, own cooldowns and the visible alternative attack."""
from scripts.race import edit
fields=('base edge benefit expected hero_along almost crowd cost fraction post_mana hp enemy_fraction distance '
        'auto deny alternative cooldown waits soon threshold_extra n_allies n_enemy hero_range seconds '
        'hit_time mass trend best_target ranged_creep unit_distance point_gap').split()
tech=['pulse','orb','rift','raze','breathe','arrow','fist']
fields+=tech
# feature 0 is the standard action (1=cast). 1=issue the spell; 0=defer it.
probe="""        local threshold=(cfg.nuke or 1.02)+extra
        local selected=arm and top>threshold
        if arm and detail and expect>0 and hp>.43 and not recover and not targetMe and
           t>=(cfg.testAfter or -2) and top>threshold-.31 and top<threshold+.77 and
           (not foePoint or foe:GetHealth()/max(1,foe:GetMaxHealth())>.21) then
            local cost=(arm.GetManaCost and (bot.GetFriendlyMidTower and arm:GetManaCost(max(0,arm:GetLevel()-1)) or arm:GetManaCost())) or 100
            local alternative=option and option[4] or 0
            local x={bit(selected),top-threshold,top,expect,pokes,will,detail[1],cost,ratio,mana-cost,hp,
                 foePoint and foe:GetHealth()/max(1,foe:GetMaxHealth()) or -1,math.min(1340,fd),
                 bit(kind==5),bit(kind==6),alternative,cd,bit(reserve~=nil),max(-3,min(4,soon)),extra,
                 friend,#enemy,range,min(600,t),detail[2],detail[3],detail[4],detail[5],detail[6],detail[7],
                 dist(loc,dest),bit(tech=='pulse'),bit(tech=='orb'),bit(tech=='rift'),
                 bit(string.sub(tech,1,4)=='raze'),bit(tech=='breathe'),bit(tech=='arrow'),bit(tech=='fist')}
            cfg.testAfter=t+6.399
            local choose=selected
            -- BIT
            if selected and not choose then cfg.waitUntil=t+.531 end
            selected=choose
        end
        if selected then"""
tape="""            cfg.trialIndex=(cfg.trialIndex or 0)+1
            local token=string.sub(cfg.castTape,cfg.trialIndex,cfg.trialIndex)
            if token~='1' and token~='0' then error('cast comparison tape exhausted') end
            choose=token=='1'
            local v={}
            for i,y in ipairs(x) do v[i]=fmt('%.5f',y) end
            print(fmt('V5_DRAWCAST %d %d %d %s %d %s',id,step,cfg.trialIndex,tech,bit(choose),table.concat(v,' ')))"""
deterministic="""            if cfg.learnedSpend then
                local advantage=castGain(x)
                local margin=cfg.castFloor or .055
                if advantage>margin then choose=true elseif advantage<(-margin) then choose=false end
                if choose~=selected and cfg.spendingTrace then
                    print(fmt('V5_SWITCHCAST %d %d %s %d %d %.4f',id,step,tech,bit(selected),bit(choose),advantage))
                end
            end"""
def augment(s,trained=None):
    original="        if arm and top>(cfg.nuke or 1.02)+extra then"
    # A pause concerns only the lane farm spell. Keep defensive responses and
    # regular decisions enabled during the next four observations.
    k='        local arm,top,method,dest,lock,expect,pokes,will,tech='
    s=edit(s,k,'        if cfg.waitUntil and t<cfg.waitUntil then return end\n        local detail=nil\n'+k)
    k='            local hit=0'
    s=edit(s,k,'            local sample=nil\n'+k)
    k='                            score=score+add;cs=cs+1'
    # Prioritize a likely last hit contribution, not the last item in the list.
    s=edit(s,k,"""                            if not sample or add>sample[8] then
                                sample={0,dt,left/max(1,dmg),min(4,v.m.slope*dt/max(1,dmg)),bit(v.u==best),
                                        bit(v.range),min(4,v.d/500),add}
                            end
"""+k)
    k='            if utility>top then'
    s=edit(s,k,k+'\n                detail=sample\n                if detail then detail[1]=crowd end')
    replacement=probe.replace('            -- BIT',tape if trained is None else deterministic)
    if trained is not None:
        replacement=replacement.replace('if arm and detail','if cfg.learnedSpend and arm and detail')
        assert 'castTape' not in trained and 'local function castGain' in trained
    return (trained or '')+'\n'+edit(s,original,replacement)
def test():
    from verify import LuaRuntime
    from arena import configuration
    from scripts import strike
    vm=LuaRuntime()
    assert len(fields)==38
    for src in ('code_flight14','mix_beam_cast','code_phase32','code_shadow51','code_dragon46'):
        clean=configuration(src)
        for body in (None,'local function castGain(x) return .2 end'):
            code=augment(clean,body)
            if body:assert 'castTape' not in code and 'trialIndex' not in code
            vm.compile(code)
