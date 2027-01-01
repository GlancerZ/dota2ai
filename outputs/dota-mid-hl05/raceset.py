"""Train on pre-decision hero and wave features linked to separately observed outcomes.
Splits are by whole new game. Consecutive windows of the same unit are correlated."""
from champions import *
from profile5 import events
from scripts import race,strike
from forensics import games
from windows import extract
from trees import features,quality,predict,render,fit,NAMES
from verify import LuaRuntime
import gzip,csv
import numpy as np
from statistics import mean
COLUMNS=NAMES+race.FIELDS+['vs_arrival','vs_shot','vs_balance','vs_hp']
def merge(r,c):
    x=features(r)
    assert len(x)==len(NAMES) and len(c)==len(race.FIELDS)
    x+=c
    x += [c[0]-x[5],c[2]-x[5],x[3]-c[5],x[4]-c[5]]
    return x
def logged(base,tag,idx):
    p=retrieve(base)
    src='record_'+tag+str(idx)
    code=race.augment(strike.augment(configuration(p['source'])))
    freeze(HERE/'policies'/(src+'.lua'),code)
    return alter(change(p,source=src),castTrace=True,collect=True)
def collect(a,b,label='race17',seed=106000000,n=2):
    actors=dict(first=logged(a,label,0),second=logged(b,label,1))
    check(actors)
    matches=list(allpairs('first','second',int(seed),int(n)))
    # Each quartet contains both actor assignments on both sides. The partition is defined below.
    run(label,matches,actors)
def cache(label):
    ref=BASE/label
    assert not label.startswith(('exam','extended','stress'))
    file=ref/'duel_windows.csv.gz'
    if file.exists():return file
    streaming=gzip.open(ref/'duel_pending.csv.gz','wt')
    writer=None;num=0;obs=0;count=0;missing=0
    with streaming:
        for m,pair,q in games(label):
            count+=1
            z={(i,int(x[0]),int(x[1])):list(map(float,x[2:])) for i in [0,1] for x in q[i,'V5_RACE']}
            obs+=len(z)
            for r in extract(m,pair,q):
                key=r['player'],r['step'],r['uid']
                if key not in z:
                    missing+=1
                    continue
                late,air,*other=z[key]
                assert len(other)==len(race.FIELDS)
                for i,k in enumerate(race.FIELDS):r[k]=other[i]
                r.update(more=late,airLate=air,block=m['block'],order=int(m['match'].split('-')[-1]))
                if writer is None:
                    writer=csv.DictWriter(streaming,fieldnames=r.keys());writer.writeheader()
                writer.writerow(r);num+=1
    assert count==len(json.load(open(ref/'plan.json'))['cases'])
    assert obs>0 and num>count*10 and missing<.02*num+20,(num,missing)
    print(label,'games',count,'logged',obs,'valid',num,'unmatched',missing,flush=True)
    (ref/'duel_pending.csv.gz').replace(file)
    return file
def vectors(label):
    X=[];Y=[];after=[];shift=[];who=[];ids=[];matches=[]
    with gzip.open(cache(label),'rt') as file:
        for r in csv.DictReader(file):
            c=[float(r[k]) for k in race.FIELDS]
            x=merge(r,c)
            if not (x[4]<4 and -1.35<x[0]<2.14 and r['actual']!='duplicate'):continue
            assert np.isfinite(x).all()
            X.append(x);Y.append(int(r['label']))
            y=float(r['next'])
            after.append(-1 if y<0 else 0 if y==0 else 1 if y<=float(r['dmg']) else 2)
            r2=dict(r,eta=float(r['eta'])+4/30,pre=r['raw'],raw=r['post'],post=r['more'],air=r['airLate'])
            shift.append(merge(r2,c))
            who.append(r['hero']);matches.append(r['match']);ids.append((r['match'],r['player'],r['uid']))
    cnt=co.Counter(ids)
    wt=np.array([min(1.,(7/cnt[i])**.5) for i in ids])
    return tuple(map(np.asarray,(X,Y,after,shift,wt,who,matches)))
def partition(label):
    plan=json.load(open(BASE/label/'plan.json'))
    n=len(plan['cases'])
    assert n%60==0 and n>=120
    # Each last-round quartet uses both swapped sides of the same two heroes.
    # Hold out both teams in two games per quartet, alternating the actor assignment.
    test=set()
    for i,m in enumerate(plan['cases']):
        if i>=n-60 and (i%2)==((i//4)%2):test.add(m['match'])
    assert len(test)==30
    return test
def inference(text,X):
    vm=LuaRuntime();fn=vm.execute(text+'\nreturn timing')
    return np.array([fn(vm.table_from(q.tolist())) for q in X])
def verify_export(text,forest,X):
    assert np.max(np.abs(inference(text,X)-predict(forest,X)))<1e-6
    vm=LuaRuntime()
    c=vm.execute(race.more+'\nreturn extend')
    for x in X[::50]:
        z=c(vm.table_from(x[:19].tolist()),vm.table_from(x[19:-4].tolist()))
        assert np.allclose(x,[z[i+1] for i in range(len(x))],atol=1e-7)
def train(label='race17',name='contest1',size=11,depth=8):
    X,Y,after,shift,wt,heroes,matches=vectors(label)
    test=partition(label)
    valid=np.asarray([q in test for q in matches])
    assert len(set(matches[valid]))==len(test)
    print('samples',len(X),valid.sum(),'features',X.shape[1],flush=True)
    split=~valid
    plain=fit(X[split,:19],Y[split],wt[split],n_trees=int(size),depth=int(depth))
    full=fit(X[split],Y[split],wt[split],n_trees=int(size),depth=int(depth))
    def measure(x):
        old=inference(configuration('timing2'),x[:,:19])
        recent=predict(plain,x[:,:19]);p=predict(full,x)
        return dict(incumbent=old,retuned=recent,duel=p)
    y=Y[valid];x=X[valid];n=after[valid]
    points=measure(x)
    later=measure(shift[valid])
    near=(x[:,0]>-.12)&(x[:,0]<1.32)
    masks=dict(all=y>=0,enemy=near&(x[:,15]==0),own=near&(x[:,15]==1),targeted=near&(x[:,26]>0),race=near&(x[:,12]>.36),in_flight=near&(x[:,21]<3),delayed=near&(n>=0))
    metrics=[]
    for group,m in masks.items():
        if not np.any(m):continue
        future=group=='delayed'
        for code,p in (later if future else points).items():
            rec=quality((n if future else y)[m],p[m,:])
            metrics.append(dict(group=group,model=code,**rec))
        print(group,int(m.sum()),'Brier',*[q['brier'] for q in metrics[-3:]],flush=True)
    info=dict(source=label,train_games=len(set(matches[split])),hold_games=len(test),holdout=sorted(test),
          train_windows=int(sum(split)),features=COLUMNS,trees=int(size),depth=int(depth),metrics=metrics,
          program=sha(Path(__file__).read_bytes()),collector=sha(Path(race.__file__).read_bytes()),
          method=sha((HERE/'trees.py').read_bytes()),sample=sha(cache(label).read_bytes()))
    for suffix,tree in [('_old',plain),('',full)]:
        src=render(tree)
        verify_export(src,tree,x[::7])
        info['sha'+suffix]=sha(src.encode())
        freeze(HERE/'policies'/(name+suffix+'.lua'),src)
    freeze(HERE/'analysis'/(name+'.json'),dumps(info))
    write_csv(HERE/'analysis'/(name+'.csv'),metrics)
    return info
def model(base,name,table='contest1',weight=1.0):
    p=retrieve(base)
    code=race.augment(configuration(p['source']),configuration(table))
    src='code_'+name
    freeze(HERE/'policies'/(src+'.lua'),code)
    q=alter(change(p,source=src),race=float(weight))
    return snapshot_actor(name,q,'Fresh last-hit timing scores with clock and visibility features, table '+table,[base])
def trial(base,name='race18',seed=107000000,table='contest1',weight=1.0,rounds=1):
    q=model(base,name,table,weight)
    return matched(retrieve(base),q,name,int(seed),n=int(rounds),collect=True)
def test():
    vm=LuaRuntime()
    s=configuration('v10')
    for src in [race.augment(s),race.augment(s,configuration('timing2')),race.augment(strike.augment(s))]:vm.compile(src)
    assert len(COLUMNS)==35
    assert [COLUMNS[i] for i in (12,21,26)]==['risk','foeAir','foeTarget']
    m=vm.execute(race.more+'\nreturn extend')
    r=list(range(1,20));c=list(range(20,32))
    out=m(vm.table_from(r),vm.table_from(c))
    assert len(out)==35 and [out[j] for j in range(32,36)]==[14,16,-21,-20]
    print('Visible race features and Lua 5.1 compiled')
if __name__=='__main__':
    for option in sys.argv[1:]:
        k,*args=option.split(':')
        {'test':test,'collect':collect,'fit':train,'trial':trial,'cache':cache}[k](*args)
