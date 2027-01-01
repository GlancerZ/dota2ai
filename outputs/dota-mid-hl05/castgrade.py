"""Empirical score for casting on a given visible creep. Only observations
on actual casts with unambiguous contacts in development games are used.
Unchosen, off-policy casts have no counterfactual label. A real paired check is required."""
from champions import *
import aim,arc,trees
from verify import LuaRuntime
from scripts import strike
from scripts.race import edit
from raceset import partition
from profile5 import events
import numpy as np
import csv
FEATURES=['mass','low','high','raw','now','eta','velocity','spread','trend','air',
          'first','n','dmg','distance','motion','rangedCreep','heroHit','fraction',
          'rangeGap','cooldown','isRaze','isSleight','isPowershot','isOrb','isPulse','isFire','isRift']
PARAMS=['h','dmg','eta','pre','raw','post','slope','air','first','n','d','speed','ranged','hero_hit','left','extra','cd']
def vector(r):
    h,dm,e,a,b,c,s,f,u,n,d,v,ranged,hero,left,extra,cd=[float(r[k]) for k in PARAMS]
    assert dm>0
    return [(h-.76*b-.24*e*s)/dm,(h-a)/dm,(h-c)/dm,(h-b)/dm,h/dm,e,e*s/dm,(c-a)/dm,(e*s-b)/dm,f/dm,
            u-e,n,dm,d,v,ranged,hero,left/dm,extra,cd]+[float(r['tech'].startswith(k)) for k in ('raze','fist','arrow','orb','pulse','breathe','rift')]
lua_features="""local function effectFeatures(h,dm,e,a,b,c,s,f,u,n,d,v,ranged,hero,left,extra,cd,shape)
    return {(h-.76*b-.24*e*s)/dm,(h-a)/dm,(h-c)/dm,(h-b)/dm,h/dm,e,e*s/dm,(c-a)/dm,(e*s-b)/dm,f/dm,
             u-e,n,dm,d,v,ranged,hero,left/dm,extra,cd,string.sub(shape,1,4)=='raze' and 1 or 0,
             shape=='fist' and 1 or 0,shape=='arrow' and 1 or 0,shape=='orb' and 1 or 0,
             shape=='pulse' and 1 or 0,shape=='breathe' and 1 or 0,shape=='rift' and 1 or 0}
end
"""
def material(labels):
    assert all(not q.startswith(('exam','stress','extended','formal')) and (BASE/q/'summary.csv').exists() for q in labels)
    a=[r for label in labels for r in aim.load(label)]
    X=np.array([vector(r) for r in a])
    y=np.array([{'cs':1,'early':2}.get(r['result'],0) for r in a])
    seen=np.asarray([r['match'] for r in a])
    pred=np.array([int(r['predicted']) for r in a])
    assert X.shape==(len(a),len(FEATURES)) and np.isfinite(X).all()
    return a,X,y,seen,pred
def verify_source(source,records,pred):
    vm=LuaRuntime()
    f=vm.execute(source+'\nreturn function(...) local x=effectFeatures(...);local a,b,c=timing(x);return x,a,b,c end')
    for i,r in enumerate(records):
        out,*v=f(*[float(r[k]) for k in PARAMS],r['tech'])
        assert np.allclose([out[k+1] for k in range(len(FEATURES))],vector(r))
        assert np.allclose(v,pred[i],atol=1e-6)
def train(name='cast1',labels=('clock10','flight14','race17'),hold=None):
    a,X,y,seen,pred=material(labels)
    if hold is None:hold=partition(labels[-1])
    valid=np.array([q in hold for q in seen])
    assert len(set(seen[valid]))>=20 and not set(seen[valid])&set(seen[~valid])
    w=np.ones(len(a))
    forest=trees.fit(X[~valid],y[~valid],w[~valid],17,6,seed=2114089)
    body=trees.render(forest)
    src=lua_features+body[body.index('local nodes='):]
    p=trees.predict(forest,X[valid])
    verify_source(src,[r for m,r in zip(valid,a) if m],p)
    # Compare against empirical calibration of the original yes/no scoring interval.
    naive=np.asarray([np.bincount(y[(pred==i)&~valid],minlength=3)/max(1,np.sum((pred==i)&~valid)) for i in (0,1)])
    fold=y[valid];probe=pred[valid]
    base=naive[probe]
    stats=[]
    for label,m in [('all',probe>=0),('favoured',probe==1),('marginal',probe==0),('hard',X[valid,4]>1)] + [
        (v,X[valid,i]>.5) for i,v in enumerate(FEATURES) if i>=20]:
        if not m.any():continue
        for how,q in [('indicator',base),('score',p)]:
            stats.append(dict(group=label,model=how,outcome=round(float(np.mean(fold[m]==1)),5),estimate=round(float(q[m,1].mean()),5),**trees.quality(fold[m],q[m])))
        print(label,sum(m),'kill brier',*[u['window_brier'] for u in stats[-2:]],'p',stats[-1]['estimate'],'obs',stats[-1]['outcome'])
    counts={k:int(np.sum(seen==k)) for k in sorted(set(seen))}
    meta=dict(labels=list(labels),features=FEATURES,n_train=int(np.sum(~valid)),n_valid=int(np.sum(valid)),matches_train=len(set(seen[~valid])),
        matches_valid=len(set(seen[valid])),heldout=sorted(hold),grouped=counts,method=sha(Path(__file__).read_bytes()),algorithm=sha((HERE/'trees.py').read_bytes()),
        naive=naive.tolist(),sha=sha(src.encode()),inputs={k:sha((BASE/k/'aim.csv').read_bytes()) for k in labels},metrics=stats)
    freeze(HERE/'policies'/(name+'.lua'),src)
    freeze(HERE/'analysis'/(name+'.json'),dumps(meta))
    write_csv(HERE/'analysis'/(name+'.csv'),stats)
    return meta
def augment(s,forest):
    prefix='local effectScore,effectVector=(function()\n'+forest+'\nreturn timing,effectFeatures\nend)()\n'
    if 'local raw=forecast(v.u,own,allies,dt)' in s:
        s=edit(s,'local raw=forecast(v.u,own,allies,dt)','local raw,preS,postS,firstS,nS,airS=forecast(v.u,own,allies,dt)')
    assert 'raw,preS,postS,firstS,nS,airS' in s
    k='                        if left>1 and left<=dmg*.995 then'
    s=edit(s,k,"""                        local belief=nil
                        if (cfg.skillTrust or 0)>0 and v.h<=290 and dmg>0 and left>-.34*dmg and left<1.47*dmg then
                            local speed=min(520,sqrt((v.m.vx or 0)^2+(v.m.vy or 0)^2))
                            local vec=effectVector(v.h,dmg,dt,preS,raw,postS,v.m.slope,airS,firstS,nS,v.d,
                                 speed,bit(v.range),hit,left,v.d-range,cd,shape)
                            local gone,ok,early=effectScore(vec)
                            belief=ok
                        end
                        if (left>1 and left<=dmg*.995) or
                           (belief and belief>(cfg.spellExtra or .63) and left>1 and left<dmg*1.30) then""")
    k='                            score=score+add;cs=cs+1'
    s=edit(s,k,"""                            if belief then
                                local trust=cfg.skillTrust or 0
                                local prior=(cfg.skillPrior or .68)
                                local scale=min(1.35,max(.20,belief/prior))
                                add=add*(1+trust*(scale-1))
                            end
"""+k)
    return prefix+s
def trial(base='paired_air',tag='cast28',seed=127000000,weight=.85,rounds=1,table='cast1'):
    p=retrieve(base);src=configuration(p['source'])
    code='code_'+tag
    frozen=configuration(table)
    freeze(HERE/'policies'/(code+'.lua'),augment(src,frozen))
    q=snapshot_actor(tag,alter(change(p,source=code),skillTrust=float(weight)),'Learn confidence of a likely kill from visible cast characteristics.',[base])
    left='cast_'+tag+'p';right='cast_'+tag+'q'
    first=strike.augment(src)
    freeze(HERE/'policies'/(left+'.lua'),first)
    freeze(HERE/'policies'/(right+'.lua'),augment(first,frozen))
    x=alter(change(p,source=left),castTrace=True);y=alter(change(q,source=right),castTrace=True)
    check(dict(x=x,y=y))
    return matched(x,y,tag,int(seed),n=int(rounds),collect=True)
def test():
    from scripts import race
    a,x,y,m,k=material(['clock10','flight14'])
    forest=trees.fit(x,y,np.ones(len(x)),4,5)
    b=trees.render(forest)
    src=lua_features+b[b.index('local nodes='):]
    verify_source(src,a,trees.predict(forest,x))
    code=configuration(retrieve('paired_air')['source'])
    vm=LuaRuntime()
    for example in (code,strike.augment(code),race.augment(code,configuration('timing2'))):
        vm.compile(augment(example,src))
    print(len(x),'labels. Feature and inference round trips matched.')
if __name__=='__main__':
    for opt in sys.argv[1:]:
        job,*args=opt.split(':')
        {'fit':train,'test':test,'trial':trial}[job](*args)
