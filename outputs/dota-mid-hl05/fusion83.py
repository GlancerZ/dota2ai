"""Build the six-hero controller reproducibly from independently reviewed deltas.
Include optional tables only by name, and retain one explicit build manifest.
No server-only labels, exploration tape, random test or instrumentation flags.
"""
from champions import *
from scripts import survivor,creeprate,echo82,probe_cast,denyspace,coverboth,radius,counterclass
from scripts.race import edit
from verify import LuaRuntime
import hybrid44,impact71,verify,sys,routes
EXT={'residualClock':'impact','rateCreep':'rate','sourceRisk':'credible',
     'echoBow':'bow','bowClock':'bow','freeDeny':'skip','shareReach':'two','shortFlight':'near',
     'learnedSpend':'cost','vsShooter':'countertype'}
MODULES={**hybrid44.MODULES,**hybrid44.NEW,**EXT}
TRACE=hybrid44.TRACE+['traceClock','traceCreepRate','traceSurvival','echoTrace','logDenyPick','tracePair','radiusTrace',
    'traceBand','cycleTrace','tapeDeny','castTape','exploreChoice','delivery','river','riverTest']
BAD=['tapeDeny','V5_DNLAB','castTape','V5_DRAWCAST','V5_WINDOW','choiceIndex','exploreChoice','V5_BOTH',
     'trialIndex','OB_MOB','OB_DAMAGE','OB_HURT','PlayerResource','math.random','os.execute','io.open']
def pass_values(text):
    # Valve loads this function inside a second closure, which makes the
    # 60-upvalue limit tighter than standalone Lua. These immutable scalars
    # belong to the current decision. Pass them directly instead of capturing.
    terms='id,step,hp,range,ms,point,period,proj,damage,cd,ranged,bot,name,fd'
    assert text.count('consider(')==3
    for point in ['k','5','6']:
        key='consider(u,'+point+')'
        text=edit(text,key,'consider(u,'+point+','+terms+')')
    split=text.index('local function decide(')
    prior,body=text[:split],text[split:]
    # Helpers and fitted tables are read-only. Capture one private table.
    names=[]
    for term in ('twoTargets closerSpot castGain freeDeny observeBow hxBowEstimate sourceChance '
            'creepEstimate clockError preferAttack slashDelay skillPower extend features timing '
            'covered raceScore effectScore effectVector chipRank chipVector').split():
        pattern=r'(?<![.\w])'+term+r'(?=\()'
        if not re.search(pattern,body):continue
        assert re.search(r'\b'+term+r'\b',prior)
        assert not re.search(r'local function '+term+r'\b',body),term
        body=re.sub(pattern,'hxFunctions.'+term,body)
        names.append(term+'='+term)
    return prior+'local hxFunctions={'+','.join(names)+'}\n'+body
def source(modules,forest='contest1',caster='cast1',chip_table='chip1',uplift='advantage1',contact='contact1',
           start='flight14',spells='spellgain1',denies='hold1',stubs=False,by_forest=None,by_uplift=None):
    core=set(hybrid44.MODULES.values())|set(hybrid44.NEW.values())
    assert set(modules)<=set(MODULES.values())
    code=hybrid44.source(set(modules)&core,forest,caster,chip_table,uplift,start)
    if 'impact' in modules:code=impact71.augment(code,configuration(contact))
    if 'rate' in modules:code=creeprate.augment(code,configuration('creep1'))
    if 'credible' in modules:code=survivor.augment(code,configuration('risk1'))
    if 'bow' in modules:code=echo82.augment(code,configuration('bow1'))
    if 'countertype' in modules:code=counterclass.augment(code)
    if 'skip' in modules:code=denyspace.augment(code,'local function freeDeny(x) return 0 end' if stubs else configuration(denies))
    if 'cost' in modules:code=probe_cast.augment(code,'local function castGain(x) return 0 end' if stubs else configuration(spells))
    if 'near' in modules:code=radius.augment(code)
    if 'two' in modules:code=coverboth.augment(code)
    if by_forest:
        assert 'race' in modules
        code=routes.insert(code,'raceScore',forest,by_forest)
    if by_uplift:
        assert 'uplist' in modules
        code=routes.insert(code,'preferAttack',uplift,by_uplift)
    if len(modules)>=6:
        code=pass_values(code)
        head=code[:code.index('local function decide(')]
        closures=LuaRuntime().execute(head+'\nreturn hxFunctions')
        assert set(closures)==set(re.findall(r'hxFunctions\.(\w+)',code))
    assert all(k not in code for k in BAD),[k for k in BAD if k in code]
    LuaRuntime().compile(code)
    return code
def environment(text,profile):
    # Standalone compilation can miss the Lua 5.1 limit on variables captured
    # from the shared wrapper. Compile all relevant actual engine scripts here.
    a=change(profile,source='current')
    vm=LuaRuntime()
    setup=(C/'config00.lua').read_text()+'\n'+verify.settings()
    head,prog=compose(side('windrunner','x'),side('dragon_knight','y'),dict(x=a,y=a),{'current':text})
    base=verify.patch((C/'lane/player.lua').read_text(),prog)
    host,shop=verify.scripts(setup,head,base,(C/'lane/lab.lua').read_text())
    for src in [setup+head+'\nlocal HOME_MODEL,AWAY_MODEL={},{}\n'+base,(HERE/'observer.lua').read_text()+host,shop]:
        vm.compile(src)
def select(base,parts,overrides=None):
    p,owners,changes=hybrid44.build(base,parts,overrides)
    modules={feature for key,feature in MODULES.items() if any(assign(p,h).get(key) for h in BOTS)}
    for hero in BOTS:
        c=assign(p,hero)
        assert not any(c.get(k) for k in TRACE)
        assert not (c.get('prehit') and c.get('chip'))
        assert not c.get('onePhase') or hero=='puck'
        assert not c.get('slashClock') or hero=='ember_spirit'
        assert not c.get('soulBonus') or hero=='nevermore'
        assert not c.get('wyrmFlag') or hero=='dragon_knight' and c.get('wyrmPower')
        assert not c.get('pullRanged') or c.get('pull')
        assert not c.get('secondary') or (hero=='ember_spirit' and c['secondary']!='void_spirit_aether_remnant')
        assert not c.get('echoBow') or hero=='dragon_knight'
        assert not c.get('shareReach') or hero not in RANGED
        assert not c.get('shortFlight') or hero in RANGED
        assert not c.get('vsShooter') or c.get('vsMelee')
        assert c.get('minDelay',8)>=8 and 1<=len(c['opening'])<=6
        if 'race' in modules and 'race' not in c:p=change(p,[hero],race=0)
    return p,owners,changes,modules
def plan(name,base,parts,reason,overrides=None,**tables):
    assert re.fullmatch('[a-z][a-z_0-9]{1,24}',name)
    assert 'stubs' not in tables
    p,owners,changes,modules=select(base,parts,overrides)
    for field,parameter in (('by_forest','race'),('by_uplift','chooseNow')):
        flags=tables.get(field,{})
        assert all(assign(p,h).get(parameter) for h in flags)
    body=source(modules,**tables)
    for key,k in MODULES.items():
        if any(assign(p,h).get(key) for h in BOTS):assert 'cfg.'+key in body,key
    environment(body,p)
    src='build_'+name
    freeze(HERE/'policies'/(src+'.lua'),body)
    p=change(p,source=src)
    check(dict(child=p,parent=retrieve(base)))
    info=dict(profile=name,start=base,choices=parts,reason=reason,overrides=overrides or {},
        contributors={k:sha((REGISTRY/(k+'.json')).read_bytes()) for k in set(owners)},
        tables=tables,modules=sorted(modules),changes=changes,
        profile_sha=sha(dumps(p).encode()),lua_sha=sha(body.encode()),compiler=sha(Path(__file__).read_bytes()),
        routing=sha(Path(routes.__file__).read_bytes()))
    freeze(HERE/'analysis'/(name+'_recipe.json'),dumps(info))
    return snapshot_actor(name,p,reason,list(dict.fromkeys(owners)))
def rebuild(name):
    r=json.loads((HERE/'analysis'/(name+'_recipe.json')).read_bytes())
    assert r['profile']==name and r['compiler']==sha(Path(__file__).read_bytes())
    assert r['routing']==sha(Path(routes.__file__).read_bytes())
    a=plan(name,r['start'],r['choices'],r['reason'],r['overrides'],**r['tables'])
    assert sha(dumps(a).encode())==r['profile_sha'] and a==retrieve(name)
    return a
def test():
    for label,parts in [('levelup',[]),('combined81',['x_cast','change38'])]:
        p,_,_,features=select('levelup',parts)
        src=source(features)
        assert configuration(retrieve(label)['source'])==src
        assert all(assign(p,h)==assign(retrieve(label),h) for h in BOTS)
        environment(src,p)
        print(label,'identical to original')
    initial=select('levelup',[])[-1]
    options=['impact','rate','credible','bow','cost','two','skip','near','countertype']
    for feature in options:
        matches=initial|{feature}
        code=source(matches,stubs=True)
        environment(code,p)
        print(feature,'ok')
    for extras in [set(options),set(MODULES.values())]:
        code=source(initial|extras,stubs=True)
        environment(code,p)
        print(len(extras),'extensions',len(code),'characters')
    forest=dict(windrunner='contest1_old',dragon_knight='creep_race_base')
    uplift=dict(ember_spirit='press1',dragon_knight='press1',void_spirit='deny1')
    for modules in (initial|{'race','uplist'},set(MODULES.values())):
        code=source(modules,forest='creep_race_corr',by_forest=forest,by_uplift=uplift,stubs=True)
        environment(code,p)
        routes.verify(code,'raceScore','creep_race_corr',forest)
        routes.verify(code,'preferAttack','advantage1',uplift)
if __name__=='__main__':
    action,*args=sys.argv[1:]
    {'test':test,'check':rebuild}[action](*args)
