"""Refine movement and turning error at first contact with a shallow residual table.
Only values captured at decision time are inputs. Require a server contact on the
ordered unit and an independently observed launch. Count vanished targets separately.
The action queue remains eight ticks. No sampling from reserved evaluation games."""
from champions import *
from forensics import games,records
from verify import LuaRuntime
import swingfit,countervalue,arms
from scripts.race import edit
import numpy as np
from collections import Counter,defaultdict
import csv,gzip,io,sys
TERMS='point speed period cosine forward moving reach proj ms d height cd since_walk'.split()
RELEVANT='windup forward_distance drift_distance remaining reach_margin tau frontal close_now motion'.split()
SRC='choice37'
LATER=('beam27','cast28','flight14')
def estimate(beta,reading):
    q,d=swingfit.feature(reading)
    return min(2.2,max(.415,q+float(np.dot(d,beta))))
def examples(tag):
    assert tag in (SRC,*LATER)
    beta=json.loads((HERE/'analysis/swing1.json').read_bytes())['beta']
    assert configuration('code_flight14').startswith('local empirical={'+','.join(str(x) for x in beta)+'}')
    for case,pair,d in games(tag):
        swings={(p,int(z[0]),int(z[1]),int(z[2])):list(map(float,z[3:])) for p in range(2) for z in d[p,'V5_SWING']}
        used=set();active=Counter()
        for v in records(case,pair,d):
            p=v['p'];kind=v['kind']
            key=p,v['step'],kind,v['uid']
            if key not in swings:continue
            s=swings[key]
            assert len(s)==len(swingfit.KEYS)
            if 'launch' not in v or 'entity' not in v:continue
            obs=dict(zip(swingfit.KEYS,s))
            obs['hero']=pair[p]['hero']
            old=estimate(beta,obs)
            hit=v['result'] in ('success','early','tie') and 'real_eta' in v
            if not hit and v['result'] not in ('opponent','late','automatic'):continue
            target=v.get('real_eta',-1)
            if hit and not .33<=target<=2.25:continue
            if hit:
                token=(p,v['entity'],round(v['impact']*30))
                if token in used:continue
                used.add(token)
            elif 'dead' not in v:continue
            stop=v.get('dead',0)-v.get('t',0)+8/30 if 'dead' in v else -1
            projected=v['launch']+v['flight']+8/30
            yield dict(match=case['match'],p=p,kind=kind,usable=int(hit),step=v['step'],uid=v['uid'],
               status=v['result'],**obs,time=round(target,6),sampled=round(projected,6),
               old=round(old,6),expired=round(stop,6))
def extract(tag):
    path=BASE/tag/'contact71.csv.gz'
    if not path.is_file():
        raw=list(examples(tag))
        assert raw and len({r['match'] for r in raw})==len(json.loads((path.parent/'plan.json').read_bytes())['cases'])
        f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(raw[0]))
        w.writeheader();w.writerows(raw)
        path.write_bytes(gzip.compress(f.getvalue().encode(),compresslevel=4,mtime=0))
    with gzip.open(path,'rt') as s:result=list(csv.DictReader(s))
    print(tag,len(result),'matched',sum(r['usable']=='1' for r in result),flush=True)
    return result
def data(tags):
    all_=[s for tag in tags for s in extract(tag)]
    def x(r):
        v=[float(r[k]) for k in TERMS]
        point,speed,period,cosine,forward,moving,reach,proj,ms,d,height,cd,walking=v
        return [int(r['kind']=='6'),*[int(r['hero']==h) for h in BOTS],*v,point/speed,d-8/30*forward,d+8/30*moving,
          (d-reach)/ms,d-reach,float(r['old']),int(cosine>.95),int(d<=reach),moving-forward]
    matrix=np.array([x(r) for r in all_],dtype=float)
    assert np.isfinite(matrix).all()
    return matrix,all_
if __name__=='__main__' and sys.argv[1]=='collect':
    for k in [SRC,*LATER]:extract(k)

RATE=.21
CLAMP=.136
COUNT=19
def train(x,y,game):
    rng=np.random.default_rng(8235)
    names=np.unique(game)
    y=np.clip(y,-7.5,7.5)
    pred=np.zeros(len(y));trees=[]
    for j in range(COUNT):
        residual=np.clip(y-pred,-3.5,3.5)
        idx=np.isin(game,rng.choice(names,size=int(.83*len(names)),replace=False))
        t=countervalue.table(x[idx],residual[idx],max(45,int(.0045*len(y))),4,2088+j,22)
        pred+=RATE*countervalue.infer(t,x,23)
        trees.append(t)
    return trees
def render(trees):
    text=countervalue.encode(trees,23)
    text=text.replace('uplift','hxClockTable').replace('branches','hxClockRoots').replace('preferAttack','clockError')
    text=edit(text,'return sum/#hxClockRoots','return math.max(-.136,math.min(.136,sum*'+str(RATE)+'/30))')
    return text
def adjust(trees,x):
    v=sum(countervalue.infer(t,x,23) for t in trees)
    return np.clip(v*RATE/30,-CLAMP,CLAMP)
def augment(s,src):
    assert 'cfg.residualClock' not in s
    a='        local learnedTime=aimClock(speed,cosine,forward,moving,d,p.z-loc.z,t-walkAt+.28)'
    v="""        if cfg.residualClock then
            local sample={bit(k==6),"""+','.join("bit(name=='"+h+"')" for h in BOTS)+""",
                point,speed,period,cosine,forward,moving,range,proj,ms,d,p.z-loc.z,cd,t-walkAt+.28,
                point/speed,d-8/30*forward,d+8/30*moving,(d-range)/ms,d-range,learnedTime,
                bit(cosine>.95),bit(d<=range),moving-forward}
            local shift=cfg.residualClock*clockError(sample)
            learnedTime=min(2.2,max(.415,learnedTime+shift))
            if cfg.traceClock then m.calibrated=shift end
        end"""
    s=edit(s,a,a+'\n'+v)
    b="            print(fmt('V5_SWING %d"
    s=edit(s,b,"""            if cfg.traceClock then
                print(fmt('V5_SHIFT %d %d %d %d %.5f',id,step,kind,stampUnit(u).uid,stampUnit(u).calibrated or 0))
            end
"""+b)
    return src+'\n'+s
def fit(name='contact1'):
    tx,tr=data([SRC]);x,obs=data(LATER)
    unique={r['match'] for r in tr};test={r['match'] for r in obs}
    assert not unique&test and len(unique)==360 and len(test)==180
    flag=np.array([r['usable']=='1' for r in tr]);game=np.array([r['match'] for r in tr])
    diff=np.array([float(r['time'])-float(r['old']) for r in tr])
    ts=train(tx[flag],30*diff[flag],game[flag])
    patch=render(ts)
    vm=LuaRuntime()
    fn=vm.execute(patch+'\nreturn clockError')
    delta=adjust(ts,x)
    assert np.allclose(delta,[fn(vm.table_from(z.tolist())) for z in x],atol=1e-7)
    for source in ['code_flight14','mix_levelup','mix_beam_cast']:
        vm.compile(augment(configuration(source),patch))
    baseline=np.array([float(r['old']) for r in obs])
    after=np.clip(baseline+delta,.415,2.2)
    targets=np.array([float(r['time']) for r in obs])
    impact=np.array([float(r['sampled']) for r in obs])
    bound=np.array([float(r['expired']) for r in obs])
    matched=targets>0
    hero=np.array([r['hero'] for r in obs])
    kind=np.array([int(r['kind']) for r in obs])
    profiles=[]
    for k,sel in [('all',kind>0),('last',kind==5),('deny',kind==6),*[(h,hero==h) for h in BOTS]]:
        a=sel&matched;z=sel&~matched
        r=dict(group=k,matched=int(a.sum()),missing=int(z.sum()),
           abs_move_ms=round(float(np.mean(abs(delta[sel])))*1000,3))
        for code,clock in [('before',baseline),('after',after)]:
            err=1000*(clock[a]-targets[a])
            r.update({code+'_'+key:None if v is None else round(float(v),4) for key,v in dict(mae=abs(err).mean(),
              median=np.median(err),p90=np.quantile(abs(err),.9),within_one=np.mean(abs(err)<=1000/30),
              postlaunch_mae=1000*np.mean(abs(impact[z]-clock[z])) if z.any() else None,
              before_expiry=np.mean(clock[z]+.036<bound[z]) if z.any() else None).items()})
        print(k,r['matched'],r['missing'],*[r['before_'+m] for m in ['mae','median','p90','postlaunch_mae']],
            '->',*[r['after_'+m] for m in ['mae','median','p90','postlaunch_mae']])
        profiles.append(r)
    fields=['ally',*BOTS,*TERMS,*RELEVANT]
    assert len(fields)==tx.shape[1]
    spec=dict(train=SRC,check=LATER,train_matches=len(unique),check_matches=len(test),rows=int(flag.sum()),not_fitted=int(sum(~flag)),
        fields=fields,rounds=COUNT,rate=RATE,clip=CLAMP,trees=ts,summary=profiles,
        evidence={k:sha((BASE/k/'contact71.csv.gz').read_bytes()) for k in [SRC,*LATER]},lua_hash=sha(patch.encode()))
    freeze(HERE/'analysis'/(name+'.json'),dumps(spec))
    write_csv(HERE/'analysis'/(name+'.csv'),profiles)
    freeze(HERE/'policies'/(name+'.lua'),patch)
    return spec
def trial(base='levelup',tag='impact71',seed=166000000,n=1):
    ref=retrieve(base)
    key='code_'+tag
    s=augment(configuration(ref['source']),configuration('contact1'))
    freeze(HERE/'policies'/(key+'.lua'),s)
    variants={}
    for arm,mix in [('trial',1.),('mild',.55)]:
        profile=alter(change(ref,source=key),residualClock=mix)
        q=snapshot_actor(tag+arm,profile,'Adjust predicted physical impact only, scale '+str(mix),[base])
        variants[arm]=alter(q,traceClock=True)
    arms.run_study(tag,ref,variants,BOTS,BOTS,int(seed),int(n),rival=ref)
    return inspect(tag)
def inspect(tag):
    result=[]
    for case,pair,d in games(tag):
        for p,row in enumerate(pair):
            calls=d[p,'V5_SHIFT']
            if row['policy'] in ('reference','rival'):
                assert not calls
                continue
            assert len(calls)==len(d[p,'V5_SWING'])
            shifts=[float(x[-1]) for x in calls]
            if shifts:
                result.append(dict(match=case['match'],hero=row['hero'],policy=row['policy'],n=len(shifts),
                    mean_ms=round(1000*mean(shifts),3),mean_abs_ms=round(1000*mean(map(abs,shifts)),3)))
    assert result
    write_csv(BASE/tag/'timing.csv',result)
if __name__=='__main__' and sys.argv[1]!='collect':
    op,*args=sys.argv[1:]
    {'fit':fit,'trial':trial,'report':inspect}[op](*args)
