"""Small controlled trials with a fixed opponent to isolate a hero-specific adaptation.
Compare identical seats and opponent identity, even for a single changed hero."""
from league5 import *
from collections import defaultdict
from statistics import mean
import copy
RANGED=GROUPS['archer'];MELEE=GROUPS['melee']
def schedule(actors,foes,seed,rounds=1,seconds=300):
    games=[];j=0
    for r in range(rounds):
        for h in actors:
            for v in foes:
                if h==v:continue
                for k in ('reference','trial'):
                    g=fixture(h,v,k,'rival',seed+len(games),j,seconds)
                    games.append(g)
                    g=fixture(v,h,'rival',k,seed+len(games),j,seconds)
                    games.append(g)
                j+=1
    random.Random(seed).shuffle(games)
    return games
FIELDS='lh deny lh3 opp_lh xp netxp netgold deaths kills value health low_pct margin_xp margin_gold learning'.split()
def compare_as(data,prefix=''):
    pairs=defaultdict(dict)
    for r in data:
        if r['policy'] not in ('reference','trial'):continue
        k=r['hero'],r['opponent'],r['side'],r['block']
        assert r['policy'] not in pairs[k]
        pairs[k][r['policy']]=dict(r,learning=grade(r))
    out=[]
    for h in ['all',*BOTS]:
        subset=[(q,v) for q,v in pairs.items() if h=='all' or q[0]==h]
        if not subset:continue
        rng=np.random.default_rng(4731)
        clusters=defaultdict(list)
        left=[];right=[]
        for (hero,foe,side,block),p in subset:
            assert p.keys()=={'reference','trial'}
            a,b=p['trial'],p['reference']
            fields=[k for k in FIELDS if k in a and k in b]
            x=np.array([a[k] for k in fields]);y=np.array([b[k] for k in fields])
            left.append(x);right.append(y)
            clusters[hero,foe].append(x-y)
        x=np.mean(left,axis=0);y=np.mean(right,axis=0)
        v=np.array([np.mean(z,axis=0) for z in clusters.values()])
        assert np.allclose(np.mean(v,axis=0),x-y)
        lo,hi=np.quantile(v[rng.integers(len(v),size=(5000,len(v)))].mean(1),[.025,.975],axis=0)
        for i,k in enumerate(fields):
            out.append(dict(group=h,metric=k,comparisons=len(left),matchups=len(v),trial=round(float(x[i]),4),reference=round(float(y[i]),4),
               diff=round(float(x[i]-y[i]),4),lo=round(float(lo[i]),4),hi=round(float(hi[i]),4)))
    print(prefix,' '.join(f"{r['metric']}={r['diff']}" for r in out if r['group']=='all' and r['metric'] in ('lh','deny','opp_lh','netxp','deaths','learning')),flush=True)
    return out
def contrast(tag,reference,trial,actors,foes,seed,rounds=1,rival=None,seconds=300):
    setups=dict(reference=reference,trial=trial,rival=rival or reference)
    games=schedule(actors,foes,seed,rounds,seconds)
    data=run(tag,games,setups)
    out=compare_as(data,tag)
    write_csv(BASE/tag/'controlled.csv',out)
    freeze(BASE/tag/'lineup.py',Path(__file__).read_text())
    return out
def change(a,heroes=BOTS,source=None,**kw):
    p=copy.deepcopy(a)
    if source is not None:p['source']=source
    for h in heroes:p['heroes'].setdefault(h,{}).update(kw)
    return p
def alter(a,**kw):
    p=copy.deepcopy(a)
    for h in BOTS:
        for k in kw:p['heroes'].setdefault(h,{}).pop(k,None)
    p['config'].update(kw)
    return p
def test():
    r=[]
    for g in schedule(MELEE,RANGED,526733,2):
        for i,player in enumerate(g['sides']):
            if player['policy']=='rival':continue
            h=BOTS.index(player['hero']);b=BOTS.index(g['sides'][1-i]['hero'])
            lhs=15+h-b+i+(player['policy']=='trial')
            r.append(dict(player,side=i,block=g['block'],opponent=BOTS[b],lh=lhs,deny=4,opp_lh=19,lh3=12,netxp=10,netgold=10,xp=2215,deaths=0,kills=0,low_pct=3))
    s=compare_as(r,'internals')
    assert len(r)==72 and all(z['diff']==1 for z in s if z['metric']=='lh')
if __name__=='__main__':test()
