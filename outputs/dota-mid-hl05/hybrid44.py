"""Assemble a deterministic shared controller plus explicit hero-specific transfers.
Only isolated, enumerated extensions are allowed. Randomized trial code never exports."""
from combine35 import *
from scripts import grouped,budget,choice,punish,secondary,wrath,resist,sequence
import arms,raceset,practice_check
NEW={'wyrmPower':'wrath','chooseNow':'uplist','counterHit':'counter','secondary':'secondary','ration':'budget','refuel':'budget'}
NEW.update(resistance='resist',wyrmFlag='resist',soulBonus='resist',slashClock='sequence')
TRACE=['wyrmTrace','budgetTrace','tradeTrace','secondaryTrace','choiceTrace','traceRanks','sidestepTrace','arcTrace','castTrace','diagnose','collect']
def source(modules,forest='contest1',caster='cast1',chip_table='chip1',uplift='advantage1',start='flight14',stub=False):
    first=set(MODULES.values());extra=set(NEW.values())
    assert modules<=first|extra
    assert start in ('flight14','clockbase')
    q=mix(basecode(retrieve(start)),modules&first,forest,caster,chip_table)
    if 'wrath' in modules:q=wrath.augment(q)
    if 'resist' in modules:q=resist.augment(q)
    if 'sequence' in modules:q=sequence.augment(q,configuration('slash1'))
    if 'counter' in modules:q=punish.augment(q)
    if 'secondary' in modules:q=secondary.augment(q)
    if 'budget' in modules:q=budget.augment(q)
    if 'uplist' in modules:
        q=choice.augment(q,configuration(uplift) if not stub else 'local function preferAttack(x) return 0 end')
    if modules&extra:q=grouped.apply(q)
    LuaRuntime().compile(q)
    assert all(k not in q for k in ('exploreChoice','choiceIndex','V5_WINDOW','OB_DAMAGE','PlayerResource'))
    return q
def plan(name,base,parts,reason,overrides=None,forest='contest1',caster='cast1',chip_table='chip1',uplift='advantage1',start='flight14'):
    assert re.fullmatch('[a-z][a-z_0-9]{1,25}',name)
    p,suppliers,changes=build(base,parts,overrides)
    goals={**MODULES,**NEW}
    modules={flag for key,flag in goals.items() if any(assign(p,h).get(key) for h in BOTS)}
    q=source(modules,forest,caster,chip_table,uplift,start)
    for h in BOTS:
        a=assign(p,h)
        assert not (a.get('chip') and a.get('prehit'))
        assert not a.get('onePhase') or h=='puck'
        assert not a.get('pullRanged') or a.get('pull')
        assert not a.get('secondary') or h in ('ember_spirit','void_spirit')
        assert not a.get('slashClock') or h=='ember_spirit'
        assert not a.get('soulBonus') or h=='nevermore'
        assert not a.get('wyrmFlag') or (h=='dragon_knight' and a.get('wyrmPower'))
        if h=='dragon_knight' and (a.get('resistance') or a.get('wyrmFlag')):
            assert 'function U:GetUnitName()' in (HERE/'dragon.lua').read_text()
        assert all(not a.get(k) for k in ['exploreChoice','delivery','river','riverTest',*TRACE])
        assert a.get('minDelay',8)>=8 and 1<=len(a['opening'])<=6
        if 'race' in modules and 'race' not in a:p=change(p,[h],race=0)
        for k in goals:
            if a.get(k):assert 'cfg.'+k in q,k
    code='mix_'+name;freeze(HERE/'policies'/(code+'.lua'),q)
    p=change(p,source=code);check(dict(merged=p,baseline=retrieve(base)))
    contributors=[*suppliers,start]
    for k in set(contributors):retrieve(k)
    proof=dict(name=name,base=base,start=start,choices=parts,changes=changes,modules=sorted(modules),reason=reason,
        overrides=overrides or {},forest=forest,caster=caster,chip_table=chip_table,uplift=uplift,
        profile_sources={k:sha((REGISTRY/(k+'.json')).read_bytes()) for k in sorted(set(contributors))},
        compiler=sha(Path(__file__).read_bytes()),controller=sha(q.encode()))
    freeze(HERE/'analysis'/(name+'_assembly.json'),dumps(proof))
    return snapshot_actor(name,p,reason,list(dict.fromkeys(contributors)))
def contest(base='paired_air',tag='compare44',seed=143000000,rounds=2):
    ref=retrieve(base);a=retrieve('race18')
    assert base=='paired_air'
    b=raceset.model(base,'race18b','contest1_old',1.0)
    for h in BOTS:
        assert assign(a,h)==assign(b,h)==dict(assign(ref,h),race=1.0)
    return arms.run_study(tag,ref,dict(trial=a,plain=b),BOTS,BOTS,int(seed),int(rounds))
def test():
    orig=set(MODULES.values());extras=set(NEW.values())
    for subset in (set(),orig,extras,orig|extras,{'phase','counter','sprint','pull','race','chip','budget','arc'}):
        s=source(subset,stub=True)
        if not subset:assert s==configuration('code_flight14')
        print('valid Lua',len(subset),len(s))
    q=build('paired_air',[{'add':'race18','heroes':['dragon_knight','ember_spirit']},'phase32react','wyrm32fire'])[0]
    assert not assign(q,'puck').get('race') and assign(q,'puck').get('blinkAway')
    assert assign(q,'dragon_knight').get('race')==1
    assert assign(q,'dragon_knight')['skills'][2]=='dragon_knight_wyrms_wrath'
if __name__=='__main__':
    for op in sys.argv[1:]:
        cmd,*args=op.split(':')
        {'test':test,'contest':contest}[cmd](*args)
