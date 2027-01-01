"""Train the creep-on-creep damage table. One record per server impact.
Neither the spectator filter nor future unit health is read by the actor.
The health-loss check uses isolated events bracketed by two observable snapshots."""
from champions import *
from forensics import games
from verify import LuaRuntime
from collections import Counter,defaultdict
from statistics import mean,median
from scripts import creeprate,race
import csv,gzip,itertools,sys,arms
import numpy as np
TYPES=['melee','ranged','tower']
def drops(d):
    frames={(int(unit),int(frame)):int(h) for frame,unit,_,h,*__ in d[-1,'OB_FRAME']}
    hits=Counter()
    for k in (-1,0,1):
        for code in ('OB_MOB','OB_DAMAGE'):
            hits.update((int(a[1]),round(30*float(a[0]))) for a in d[k,code])
    out={}
    for q in d[-1,'OB_MOB']:
        time,unit,_,source,hp,amount,*_=q
        u=int(unit);t=round(30*float(time));hp=int(hp)
        if sum(hits[u,t+i] for i in range(-2,3))!=1:continue
        pre=[frames[u,t-i] for i in (1,2) if (u,t-i) in frames]
        post=[frames[u,t+i] for i in (1,2) if (u,t+i) in frames]
        if not pre or not post or abs(pre[0]-hp)>1:continue
        out[u,t,int(source)]=hp-post[0]
        out[u,t,-1]=hp-post[0]
    return out
def linked(tag):
    assert tag in ('probe61','cycle61')
    root=BASE/tag
    assert sha((root/'pulse.csv.gz').read_bytes())==json.loads((root/'pulse.json').read_bytes())['sha']
    with gzip.open(root/'pulse.csv.gz','rt') as f:
        bymatch=itertools.groupby(csv.DictReader(f),lambda r:r['match'])
        for (case,pair,d),(match,lines) in zip(games(tag),bymatch,strict=True):
            assert match==case['match']
            truth=drops(d)
            used=set()
            for r in lines:
                if int(r['first'])<=0 or float(r['damage'])<=0 or float(r['amount'])<=0:continue
                hit=int(r['target']),int(r['now'])+int(r['first']),int(r['source'])
                side='dk' if r['hero']=='dragon_knight' else 'api'
                token=(*hit,side)
                if token in used:continue
                used.add(token)
                actual=float(r['amount'])
                kind=TYPES[int(float(r['type']))]
                yield dict(match=match,side=side,kind=kind,target=hit[0],time=hit[1],source=hit[2],
                   raw=float(r['damage']),measured=actual,loss=truth.get(hit),ratio=actual/float(r['damage']))
def hold(r):
    i=int(r['match'].split('-')[-1])
    return i%4==((i//4+i//60)%4)
def fit(tag='cycle61',name='creep1'):
    pilot=tag=='probe61'
    items=list(linked(tag));print('unique by API',len(items))
    tr=[r for r in items if not hold(r)];val=[r for r in items if hold(r)]
    assert len({r['match'] for r in tr})==(6 if pilot else 45)
    assert len({r['match'] for r in val})==(2 if pilot else 15)
    factors={};summary=[]
    for k in TYPES:
        for s in ('api','dk'):
            t=[r for r in tr if r['side']==s and r['kind']==k]
            v=[r for r in val if r['side']==s and r['kind']==k]
            if not t or not v:
                assert pilot
                continue
            # One measured physical event per profile type. Clamp only possible outliers.
            m=round(mean(min(1.90,max(.70,a['ratio'])) for a in t),5)
            checks=[r for r in v if r['loss'] is not None]
            if k=='ranged':factors[s]=m
            mae=lambda f:round(mean(abs(a['loss']-a['raw']*f) for a in checks),4) if checks else None
            row=dict(group=s,kind=k,train=len(t),check=len(v),fit=m,observed=round(mean(a['ratio'] for a in v),5),
              health_checks=len(checks),mae_prior=mae(1),mae_new=mae(m if k=='ranged' else 1),
              mae_vs_event=round(mean(abs(a['loss']-a['measured']) for a in checks),4) if checks else None)
            summary.append(row)
            print(*row.values())
    if pilot:return
    assert all(1.32<m<1.78 for m in factors.values()) and len(factors)==2
    code='local function creepEstimate(dk) return dk and '+str(factors['dk'])+' or '+str(factors['api'])+' end\n'
    spec=dict(training=tag,check_games=15,training_games=45,groups=summary,ranged=factors,
       evidence=sha((BASE/tag/'pulse.csv.gz').read_bytes()),lua_hash=sha(code.encode()))
    freeze(HERE/'analysis'/(name+'.json'),dumps(spec))
    write_csv(HERE/'analysis'/(name+'.csv'),summary)
    freeze(HERE/'policies'/(name+'.lua'),code)
    return spec
def check_use(tag):
    callers=Counter();counts=Counter();rows_=[]
    for case,pair,d in games(tag):
        for pid,r in enumerate(pair):
            k=r['policy'];values=d[pid,'V5_RATE']
            if k in ('rival','reference'):assert not values;continue
            callers[k]+=1
            for step,src,b,a,m in values:
                assert 1.<float(m)<1.8 and float(a)>float(b)
                assert k!='air' or src.endswith('_shot')
                rows_.append(dict(match=case['match'],policy=k,hero=r['hero'],step=step,source=src,prior=b,new=a,scale=m))
            if values:counts[k]+=1
    print('modified',dict(counts),'of',dict(callers))
    if rows_:write_csv(BASE/tag/'rates.csv',rows_)
    assert callers and counts['trial']>=.9*callers['trial']
def variants(base='levelup',tag='damage74',name='creep1'):
    ref=retrieve(base)
    key='code_'+tag
    src=creeprate.augment(configuration(ref['source']),configuration(name))
    LuaRuntime().compile(src)
    freeze(HERE/'policies'/(key+'.lua'),src)
    alt={}
    for arm,amount,shots in [('trial',1.,False),('mild',.5,False),('air',1.,True)]:
        p=alter(change(ref,source=key),rateCreep=amount,projOnly=shots)
        q=snapshot_actor(tag+arm,p,'Observed ranged lane creep damage '+str(amount)+', missiles only '+str(shots),[base])
        alt[arm]=alter(q,traceCreepRate=True)
    return ref,alt
def recording(base,tag):
    ref,alt=variants(base,tag)
    recorder=creeprate.collect(race.augment(configuration(alt['trial']['source'])))
    LuaRuntime().compile(recorder)
    key='capture_'+tag
    freeze(HERE/'policies'/(key+'.lua'),recorder)
    def log(p):return alter(change(p,source=key),collect=True)
    return log(ref),{k:log(q) for k,q in alt.items()}
def pilot(base='levelup',tag='probe74',seed=170000000):
    ref,alt=recording(base,tag)
    series=list(allpairs("trial","rival",int(seed),1))
    chosen=[series[i] for i in (0,6,9,17,20,34,41,59)]
    assert {s['hero'] for m in chosen for s in m['sides'] if s['policy']=='trial'}==set(BOTS)
    run(tag,chosen,dict(trial=alt['trial'],rival=ref))
    check_use(tag)
    from learn75 import rows_
    print('matched windows',len(list(rows_(tag))))
def trial(base='levelup',tag='damage74',seed=167000000,n=1):
    ref,alt=recording(base,tag)
    arms.run_study(tag,ref,alt,BOTS,BOTS,int(seed),int(n),rival=ref)
    check_use(tag)
def test():
    dummy="local function creepEstimate(dk) return dk and 1.50 or 1.56 end"
    vm=LuaRuntime()
    for key in ('mix_levelup','code_flight14','mix_beam_cast'):
        s=creeprate.augment(configuration(key),dummy)
        vm.compile(s)
        vm.compile(creeprate.collect(race.augment(s)))
    fn=vm.execute(dummy+'''
local hxDamageLogged={}
return function(name,nom,radius,gain,only,fly)
    local cfg={rateCreep=gain,projOnly=only}
'''+creeprate.rate+'''
    local h={GetUnitName=function()return nom end,GetAttackRange=function()return radius end}
    return rateDamage(h,20,fly)
end''')
    for hero in BOTS:
        for faction in ('goodguys','badguys'):
            for x in (0,.5,1):
                for y,z in itertools.product((True,False),repeat=2):
                    for s in ('npc_dota_creep_'+faction+'_ranged','npc_dota_creep_'+faction+'_melee','npc_dota_badguys_tower1_mid','npc_dota_hero_windrunner','npc_dota_neutral_ranged'):
                        eff=x*(.50 if hero=='dragon_knight' else .56) if s.startswith('npc_dota_creep_') and s.endswith('_ranged') and (not y or z) else 0.
                        assert abs(fn(hero,s,500,x,y,z)-20*(1+eff))<1e-7
                        assert fn(hero,s,100,x,y,z)==20
    print('rate and unit masks verified')
if __name__=='__main__':
    k,*a=sys.argv[1:]
    {'fit':fit,'probe':pilot,'pilot':lambda:fit('probe61'),'trial':trial,'verify':check_use,'actors':variants,'test':test}[k](*a)
