"""Pair two creep-damage forecasts on exactly the same eligible state.
Only independent observer traces label outcomes after the match. Keep both
assignments of three disjoint hero pairings for validation in every arm."""
from champions import *
from scripts import race
from collections import Counter
from array import array
from forensics import games
from windows import extract
import numpy as np
from trees import predict,quality,fit,render
from raceset import verify_export,merge,inference,COLUMNS
import csv,gzip,io,itertools,sys,arms
from verify import LuaRuntime
PAIRS=[(BOTS[i],BOTS[i+1]) for i in (0,2,4)]
FIELDS=('pre','raw','post','more','air','airLate')
def held(a,b):return (a,b) in PAIRS or (b,a) in PAIRS
def rows_(tag):
    assert tag in ('probe74','damage74')
    for case,pair,d in games(tag):
        trial=next(s for s in pair if s['policy']!='rival')
        hold=held(pair[0]['hero'],pair[1]['hero'])
        race_={(p,int(a[0]),int(a[1])):list(map(float,a[2:])) for p in (0,1) for a in d[p,'V5_RACE']}
        clocks={(p,int(a[0]),int(a[1])):list(map(float,a[2:])) for p in (0,1) for a in d[p,'V5_BOTH']}
        assert race_.keys()==clocks.keys() and len(race_)>=12
        for r in extract(case,pair,d):
            pid=r['player']
            key=pid,r['step'],r['uid']
            if key not in race_:continue
            features=clocks[key]
            assert len(features)==12
            old=np.asarray(features[:6]);new=np.asarray(features[6:])
            code=pair[pid]['policy']
            assert (new>=old-.0011).all()
            more,flight,*foe=race_[key]
            assert len(foe)==len(race.FIELDS)
            actual=[r['pre'],r['raw'],r['post'],more,r['air'],flight]
            if code in ('rival','reference','trial','mild'):
                expected={'rival':old,'reference':old,'trial':new,'mild':(old+new)/2}[code]
                assert np.max(np.abs(expected-actual))<.056,(key,code,expected,actual)
            elif code=='air':
                assert np.max(old-actual)<.056 and np.max(actual-new)<.056
            else:raise ValueError(code)
            if r['actual']=='duplicate':continue
            for i,k in enumerate(FIELDS):r['base_'+k]=old[i];r['boost_'+k]=new[i]
            for k,v in zip(race.FIELDS,foe):r[k]=v
            r.update(block=case['block'],hold=int(hold),condition=trial['policy'],seat_version=code)
            yield r
def cache(tag):
    target=BASE/tag/'paired_rate.csv.gz'
    if target.exists():return target
    assert tag in ('probe74','damage74') and (target.parent/'summary.csv').is_file()
    part=target.with_suffix('.part')
    writer=None;counts=Counter()
    with part.open('wb') as sink,gzip.GzipFile(fileobj=sink,filename='',mode='wb',compresslevel=3,mtime=0) as z,io.TextIOWrapper(z,encoding='utf8',newline='') as out:
        for r in rows_(tag):
            if writer is None:
                writer=csv.DictWriter(out,fieldnames=list(r));writer.writeheader()
            writer.writerow(r);counts[r['match']]+=1
    assert len(counts)==(8 if tag=='probe74' else 240) and min(counts.values())>30
    part.replace(target)
    return target
def vector(r,boost,shift,foe):
    k='boost_' if boost else 'base_'
    z=([r[k+q] for q in FIELDS])
    pre,raw,post,more,air,flight=z
    u=dict(r,pre=pre,raw=raw,post=post,air=air)
    if shift:u.update(eta=float(r['eta'])+4/30,pre=raw,raw=post,post=more,air=flight)
    return merge(u,foe)
def vectors(tag):
    table=[array("d") for _ in range(4)]
    ids=[];labels=[];after=[];heldout=[];matches=[]
    with gzip.open(cache(tag),'rt') as f:
        for r in csv.DictReader(f):
            if float(r['hp'])/float(r['dmg'])>=4:continue
            foe=[float(r[k]) for k in race.FIELDS]
            original=vector(r,False,False,foe);corrected=vector(r,True,False,foe)
            if min(original[0],corrected[0])>=2.14 or max(original[0],corrected[0])<=-1.35:continue
            table[0].extend(original);table[1].extend(corrected)
            table[2].extend(vector(r,False,True,foe));table[3].extend(vector(r,True,True,foe))
            labels.append(int(r['label']))
            n=float(r['next'])
            after.append(-1 if n<0 else 0 if n==0 else 1 if n<=float(r['dmg']) else 2)
            heldout.append(r['hold']=='1')
            matches.append(r['match']);ids.append((r['match'],r['player'],r['uid']))
    group=Counter(ids)
    w=np.asarray([min(1.,(7/group[q])**.5) for q in ids])
    x=[np.frombuffer(t,dtype=np.float64).reshape(len(ids),len(COLUMNS)) for t in table]
    assert all(np.isfinite(z).all() for z in x)
    return x,np.asarray(labels),np.asarray(after),np.asarray(heldout),np.asarray(matches),w
def forecast(quality_y,systems,grid):
    out=[]
    for group,mask in grid.items():
        if np.sum(mask)<1:continue
        m=[]
        for code,proba in systems.items():
            row=dict(model=code,group=group,**quality(quality_y[mask],proba[mask]))
            out.append(row);m.append(row['brier'])
        print(group,out[-1]['n'],*m,flush=True)
    return out
def learn(tag='damage74',name='creep_race',size=13,depth=8):
    x,y,late,keep,g,w=vectors(tag)
    assert set(g[keep]).isdisjoint(g[~keep])
    assert len(set(g[keep]))==48 and len(set(g[~keep]))==192
    print('train',sum(~keep),'validate',sum(keep),flush=True)
    trees=[]
    base=configuration('timing1')
    assert base in configuration(retrieve('levelup')['source']) or base.strip() in configuration(retrieve('levelup')['source'])
    metrics=[];models={}
    for i,k in enumerate(['base','corr']):
        f=fit(x[i][~keep],y[~keep],w[~keep],int(size),int(depth))
        src=render(f)
        verify_export(src,f,x[i][keep][::4])
        freeze(HERE/'policies'/(name+'_'+k+'.lua'),src)
        trees.append(f);models[k]=sha(src.encode())
    for shift in (0,2):
        a,b=x[shift][keep],x[shift+1][keep]
        u=(late if shift else y)[keep]
        p={'prior':inference(base,a[:,:19]),'only_damage':inference(base,b[:,:19]),
           'prior_retrained':predict(trees[0],a),'both_retrained':predict(trees[1],b)}
        changed=np.abs(a[:,3]-b[:,3])>.015
        full=u>=0
        contest=(a[:,0]>-.15)&(a[:,0]<1.35)
        grid={'all':full,'changed':full&changed,'last':full&changed&(a[:,15]==0),
              'deny':full&changed&(a[:,15]==1),'competitive':full&changed&contest&(a[:,12]>.36)}
        print('current' if shift==0 else 'next','Brier:',*p,flush=True)
        items=forecast(u,p,grid)
        metrics.extend(dict(q,offset=shift*2) for q in items)
    info=dict(source=tag,games=192,held_count=48,pairings=PAIRS,train_windows=int(sum(~keep)),valid_windows=int(sum(keep)),
       columns=COLUMNS,depth=int(depth),size=int(size),file=sha(cache(tag).read_bytes()),models=models,
       training=sha(Path(__file__).read_bytes()),prior=sha(base.encode()),method=sha((HERE/'trees.py').read_bytes()),metrics=metrics)
    freeze(HERE/'analysis'/(name+'.json'),dumps(info))
    write_csv(HERE/'analysis'/(name+'.csv'),metrics)
    return info
def variant(parent,key,family,blend=.84):
    p=retrieve(parent)
    source='code_'+key
    text=race.augment(configuration(p['source']),configuration(family))
    LuaRuntime().compile(text)
    freeze(HERE/'policies'/(source+'.lua'),text)
    return snapshot_actor(key,alter(change(p,source=source),race=blend),'Opportunity score from '+family,[parent])
def trial(tag='duel75',seed=169000000,n=1):
    ref=retrieve('levelup')
    alt={'trial':variant('damage74trial',tag+'new','creep_race_corr'),
         'plain':variant('levelup',tag+'plain','creep_race_base'),
         'rate':retrieve('damage74trial')}
    return arms.run_study(tag,ref,alt,BOTS,BOTS,int(seed),int(n),rival=ref)
def test():
    plan=__import__('aggro26').plan(BOTS,BOTS,['reference','trial','mild','air'],1000,1)
    valid=[s for s in plan if held(*(v['hero'] for v in s['sides']))]
    assert len(valid)==48
    for h in BOTS:
        assert sum(any(r['hero']==h for r in s['sides']) for s in valid)==16
    print('holdout verified',PAIRS)
    s=configuration('timing1').strip()
    assert s in configuration(retrieve('levelup')['source'])
    if (BASE/'probe74/summary.csv').exists():
        x,y,late,keep,g,w=vectors('probe74')
        assert len(y)>2800 and len(set(g))==8
        assert all(len(z)==len(y) and z.shape[1]==35 for z in x)
        assert np.any(x[0][:,3]>x[1][:,3])
        assert np.all(x[0][:,3]+1e-9>=x[1][:,3])
        q=fit(x[1],y,w,2,5)
        verify_export(render(q),q,x[1][::5])
        print('pilot features',len(y),'comparison pairs',int(sum(x[0][:,3]>x[1][:,3]+.015)))
if __name__=='__main__':
    op,*args=sys.argv[1:]
    {'test':test,'learn':learn,'play':trial,'cache':cache}[op](*args)
