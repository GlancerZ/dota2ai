"""Rebuild a combined heuristic from independently tested parameters.
Never replace a hero's unrelated choices when testing a single modification.
Select by explicit experiment and hero list. A source-only change needs a module flag."""
from champions import *
from scripts import race,flying,reserve,pull,sprint,avoid,spacing,phase,ramp,soften,circle,chip,strike
import castgrade,stride33,copy
from verify import LuaRuntime
MODULES=dict(spellFlight='flight',saveAttack='save',skillTrust='confidence',pull='pull',pullRanged='pull',sprint='sprint',
             sidestep='dodge',holdEvasion='dodge',spacing='spacing',onePhase='phase',blinkAway='phase',
             rampSpell='ramp',rampWalk='ramp',prehit='soft',arcStep='arc',chip='chip',race='race')
def basecode(player):
    return configuration(player['source'])
def mix(original,modules,forest='contest1',caster='cast1',chip_table='chip1',trace=False):
    s=original
    assert modules<=set(MODULES.values())
    if 'flight' in modules:s=flying.augment(s)
    if 'save' in modules:s=reserve.augment(s)
    if 'soft' in modules:s=soften.augment(s)
    if 'ramp' in modules:s=ramp.augment(s)
    if 'phase' in modules:s=phase.augment(s)
    if 'dodge' in modules:s=avoid.augment(s)
    if 'sprint' in modules:s=sprint.augment(s)
    if 'pull' in modules:
        s=pull.augment(s)
        s=race.edit(s,'if cfg.pull and not ranged and t-drawAt>', 'if cfg.pull and (not ranged or cfg.pullRanged) and t-drawAt>')
        s=race.edit(s,'and fd>range+94','and fd>(cfg.pullRanged and 392 or (range+94))')
    if 'spacing' in modules:s=spacing.augment(s)
    if 'arc' in modules:s=circle.augment(s,stride33.guide())
    if 'chip' in modules:s=chip.augment(s,configuration(chip_table))
    if trace:s=strike.augment(s)
    if 'confidence' in modules:s=castgrade.augment(s,configuration(caster))
    if 'race' in modules:s=race.augment(s,configuration(forest))
    LuaRuntime().compile(s)
    return s
def deltas(parent,child,hero):
    p=assign(parent,hero);q=assign(child,hero)
    changes={k:v for k,v in q.items() if k not in p or p[k]!=v}
    for k in ['collect','traceRanks','castTrace','watchScroll','diagnose','sidestepTrace','arcTrace']:changes.pop(k,None)
    assert not any(k in changes for k in ['delivery','river','riverTest'])
    return changes
def build(base,parts,overrides=None):
    v=retrieve(base);seen={};changes=[];owners=[base]
    for stage in parts:
        if isinstance(stage,str):stage={'add':stage}
        stage=dict(stage)
        child=stage['add'];parents=json.loads((REGISTRY/(child+'.json')).read_text())['parents']
        parent=stage.get('from') or parents[0]
        new=retrieve(child);ref=retrieve(parent)
        owners.append(child)
        directions=stage.get('heroes',BOTS)
        assert set(directions)<=set(BOTS)
        for h in directions:
            patch=deltas(ref,new,h)
            if 'only' in stage:patch={k:value for k,value in patch.items() if k in stage['only']}
            if not patch:continue
            for k,value in patch.items():
                if (h,k) in seen and seen[h,k]!=value and not stage.get('replace'):raise ValueError((h,k,'overlap',seen[h,k],value))
                seen[h,k]=value
            v=change(v,[h],**patch)
            changes.append(dict(hero=h,source=child,parent=parent,changes=patch))
    for h,values in (overrides or {}).items():
        assert h in BOTS
        v=change(v,[h],**values);changes.append(dict(hero=h,source='explicit',changes=values))
    return v,owners,changes
def plan(name,base,parts,reason,overrides=None,forest='contest1',caster='cast1',chip_table='chip1',start='flight14'):
    assert re.fullmatch('[a-z][a-z_0-9]{1,25}',name)
    p,providers,changes=build(base,parts,overrides)
    src=basecode(retrieve(start))
    # Reconstruct extensions in a stable order from the attack-clock controller
    # (or its previously credited projectile variant).
    assert start in ('flight14','clockbase')
    assert all(assign(p,h).get('minDelay',8)>=8 and not assign(p,h).get('collect') for h in BOTS)
    modules={flag for feature,flag in MODULES.items() if any(assign(p,h).get(feature) for h in BOTS)}
    if 'race' in modules:
        for h in BOTS:
            if 'race' not in assign(p,h):p=change(p,[h],race=0)
    for h in BOTS:
        a=assign(p,h)
        assert not (a.get('chip') and a.get('prehit')),(h,'select only one pre-hit mechanism')
        assert not a.get('onePhase') or h=='puck'
        assert not a.get('pullRanged') or a.get('pull')
        assert not a.get('delivery') and not a.get('river')
    merged=mix(src,modules,forest,caster,chip_table)
    for h in BOTS:
        for k,flag in MODULES.items():
            if assign(p,h).get(k):assert 'cfg.'+k in merged,k
    code='blend_'+name
    freeze(HERE/'policies'/(code+'.lua'),merged)
    p=change(p,source=code)
    check(dict(combined=p,baseline=retrieve(base)))
    doc=dict(name=name,origin=base,foundation=start,modules=sorted(modules),transfers=changes,
          choices=parts,reason=reason,override=overrides or {},forest=forest,cast=caster,chip=chip_table,
          source=sha(merged.encode()),method=sha(Path(__file__).read_bytes()))
    temp=HERE/'analysis'/(name+'_assembly.json')
    freeze(temp,dumps(doc))
    return snapshot_actor(name,p,reason,list(dict.fromkeys(providers+[start])))
def verify():
    src=configuration('code_flight14')
    for s in (set(),set(MODULES.values()),{'race','chip','phase','confidence','dodge'},{'soft','save','flight'}):
        q=mix(src,s)
        LuaRuntime().compile(mix(src,s,trace=True))
        if not s:assert src==q
        print('Compiled',len(s),'modules',len(q))
    a,_,_=build('flight14',[dict(add='opt_time',heroes=['dragon_knight','void_spirit'])])
    assert all(assign(a,h)==assign(retrieve('paired_air'),h) for h in BOTS)
    a,_,_=build('paired_air',['phase32react','wyrm32fire'])
    assert assign(a,'puck')['onePhase'] and assign(a,'dragon_knight')['skills'][2]=='dragon_knight_wyrms_wrath'
    assert all(assign(a,h)==assign(retrieve('paired_air'),h) for h in BOTS if h not in ['dragon_knight','puck'])
    try:build('paired_air',['chip34often','chip34steady'])
    except ValueError:pass
    else:raise AssertionError('conflicting choices not detected')
if __name__=='__main__':
    if sys.argv[1]=='test':verify()
    else:raise ValueError('use a documented selection recipe')
