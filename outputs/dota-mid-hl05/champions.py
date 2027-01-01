"""Named immutable training snapshots. The training registry never reads the final exam."""
from lineup import *
from verify import check
from pathlib import Path
import copy
REGISTRY=HERE/'profiles'
def snapshot_actor(name,player,reason,parents=()):
    assert re.fullmatch('[a-z][a-z_0-9]{0,28}',name)
    REGISTRY.mkdir(exist_ok=True)
    player=alter(player,collect=False)
    digest=sha(configuration(player['source']).encode())
    record=dict(name=name,parents=list(parents),player=player,reason=reason,
        lua_sha256=digest,profile_sha256=sha(dumps(player).encode()))
    freeze(REGISTRY/(name+'.json'),dumps(record))
    check({name:player})
    return player
def retrieve(name):
    d=json.loads((REGISTRY/(name+'.json')).read_bytes())
    a=d['player']
    assert sha(dumps(a).encode())==d['profile_sha256'] and sha(configuration(a['source']).encode())==d['lua_sha256']
    return a
def trial_actor(tag,role):
    assert re.fullmatch('[a-z0-9_]{1,36}',tag)
    d=json.loads((BASE/tag/'plan.json').read_bytes())
    a=d['configs'][role]
    assert sha(configuration(a['source']).encode())==d['sources'][a['source']]
    return a
def bounds_for(name,p):
    src=configuration(p['source'])
    if name=='timing':
        b=timing('v6' if 'followUp(' in src else 'v4')
        if 'aimClock(' in src:
            b.pop('advance')
            b['etaBias']=(.0,.048,-.115,.120)
    elif name=='cast':
        b=casting()
        if 'cfg.castLag' in src:b['castLag']=(0,.063,-.14,.14)
        if 'cfg.replace' in src:b['replace']=(.59,.23,0,1.05)
        if 'cfg.combo' in src:b['combo']=(.19,.11,0,.58)
    elif name=='path':
        b=positions(False)
        if 'cfg.mix' in src:
            b.update(mix=(.00,.26,0,.9),sideways=(.6,.25,0,1.06))
    elif name=='guard':
        b=dict(guardHp=(.34,.095,.20,.62),intercept=(1.22,.37,.25,2.18),guardGap=(1.04,.34,.20,1.82),
               keep=(.58,.13,.28,.95),reserve=(.93,.30,.14,1.83),earlyDn=(.34,.15,.06,.94),
               pressure=(.20,.11,.01,.44),retry=(1.04,.21,.46,1.65))
    else:raise ValueError(name)
    for k in b:
        if 'cfg.'+k not in src:raise KeyError(k)
    for h in BOTS:
        d=assign(p,h)
        for k,(x,r,lo,hi) in b.items():
            assert lo<=d.get(k,x)<=hi,(h,k,d.get(k,x))
    return b
def normalize(p,b):
    q=copy.deepcopy(p)
    for h in BOTS:
        v=q['heroes'].setdefault(h,{})
        for k,z in [('reach',128 if h in RANGED else 104),('advance',.087 if h in RANGED else .066)]:
            if k in b and k not in assign(p,h):v[k]=z
    return q
def optimize(base,tag,key,seed,generations=3,pairs=5,spread=1,alpha=.45,check_rounds=1,shrink=(.58,.28,.14)):
    p=retrieve(base)
    bounds=bounds_for(key,p)
    start=normalize(p,bounds)
    # New directions are fitted from observed game scores only. A fresh tournament
    # compares against the original named deployment including any un-set defaults.
    search=Search(tag,start,bounds,seed,spread,alpha,pairs,shrink)
    freeze(search.path/'launcher.py',Path(__file__).read_text())
    freeze(search.path/'launch.json',dumps(dict(base=base,tag=tag,bounds=key,generations=generations,check=check_rounds)))
    v=search.fit(generations)
    snapshot_actor(tag,v,f'{generations} training generations of {key}',[base])
    if check_rounds:
        out=matched(p,v,tag+'_check',seed+70000,n=check_rounds)
        print(tag,'training check',[(x['metric'],x['diff'],x['lo'],x['hi']) for x in out if x['metric'] in ['lh','deny','xp','deaths','value']],flush=True)
    return v
def compare_profiles(base,child,label,seed,rounds=1,collect=False):
    return matched(retrieve(base),retrieve(child),label,seed,rounds,collect)
def perhero(base,child,heroes,alpha=1.0):
    assert base['source']==child['source']
    a=copy.deepcopy(base)
    for h in heroes:
        row=a['heroes'].setdefault(h,{})
        p,q=assign(base,h),assign(child,h)
        for k,v in q.items():
            if k not in p or v!=p[k]:
                if alpha==1:row[k]=v
                else:
                    assert k in p and isinstance(v,float)
                    row[k]=round(v*alpha+(1.-alpha)*p[k],5)
    return a
def validate():
    from phase7 import actor
    import tempfile
    import evolution
    with tempfile.TemporaryDirectory() as tmp:
        evolution.LEARN=Path(tmp)
        for name in ['v7','v8','v9']:
            p=actor(name,False)
            for i,task in enumerate(['timing','path','cast']+(['guard'] if name!='v7' else [])):
                b=bounds_for(task,p);p0=normalize(p,b)
                l=Search('test'+name+task,p0,b,138172+i,pairs=5)
                players,g,_,_=l.plan(0)
                assert len(g)==120 and len(set(v['seed'] for v in g))==120
                assert all(len(players[k]['heroes'])==6 for k in players)
                check(dict(child=players['p0'],parent=p))
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='test':validate()
    elif cmd=='learn':
        who,tag,key,seed,gen,pairs,sigma,alpha,checks=sys.argv[2:]
        optimize(who,tag,key,int(seed),int(gen),int(pairs),float(sigma),float(alpha),int(checks))
    elif cmd=='compare':
        a,b,k,seed,r=sys.argv[2:7];compare_profiles(a,b,k,int(seed),int(r),'collect' in sys.argv)
    else:raise ValueError(cmd)
