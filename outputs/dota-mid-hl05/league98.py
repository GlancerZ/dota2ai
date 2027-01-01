"""All combinations of two independently chosen strategy profiles.
In this six-hero league, every distinct hero pairing has two seat orders and
the full Cartesian product of strategy labels in each order. Complete rotations
give matched individual responses against *each exact opponent configuration*.
All selection here is exploratory. Play new matches after model selection.
"""
from champions import *
from collections import defaultdict,Counter
import numpy as np
import itertools,screen64,sys,random
from statistics import mean,median

METRICS=screen64.MEASURES
def design(names,seed,cycles=1):
    assert 2<=len(names)<=9 and 1<=cycles<=4 and cycles*30*len(names)**2<9999
    assert len(set(names))==len(names)
    assert all(re.fullmatch('[a-z][a-z0-9_]{1,22}',n) for n in names)
    games=[]
    for e in range(cycles):
        for i,(h,b) in enumerate(itertools.combinations(BOTS,2)):
            for p,q in itertools.product(names,repeat=2):
                for x,y,m,n in [(h,b,p,q),(b,h,q,p)]:
                    games.append(fixture(x,y,m,n,seed+len(games),e*15+i))
    random.Random(seed+117).shuffle(games)
    assert len(games)==len({q['seed'] for q in games})==cycles*30*len(names)**2
    return games

def load(names):
    actors={k:retrieve(k) for k in names}
    assert len({a['source'] for a in actors.values()})==1
    for k,q in actors.items():
        assert q['source'].startswith('common_')
        for h in BOTS:
            s=assign(q,h)
            assert not any(s.get(a) for a in ('collect','exploreChoice','delivery','castTape','tapeDeny','river','riverTest'))
            assert s.get('minDelay',8)>=8
            assert s['opening']==assign(actors[names[0]],h)['opening']
    return actors

def collect(data,names,cycles):
    paired=defaultdict(dict)
    for r in data:
        assert r['duration']==300 and r['min_delay']>=266.5 and r['initial_gold']==r['first_order_gold']==600
        h,b,side,opp=r['hero'],r['opponent'],r['seat'],r['foe']
        key=h,b,side,opp,r['block']
        assert h!=b and r['policy'] not in paired[key]
        paired[key][r['policy']]=r
    assert len(paired)==60*len(names)*cycles
    assert all(set(v)==set(names) for v in paired.values())
    assert all(len({r['match'] for r in v.values()})==len(names) for v in paired.values())
    found=Counter(k[:4] for k in paired)
    expected=Counter({(h,b,j,p):cycles for h in BOTS for b in BOTS if b!=h for j in (0,1) for p in names})
    assert found==expected
    return paired

def collapse(paired,names):
    comparisons={}
    for name in names[1:]:
        by=defaultdict(list)
        for key,arms in sorted(paired.items()):
            by[key[:2]].append(screen64.sample(arms[name])-screen64.sample(arms[names[0]]))
        comparisons[name]=dict(by)
    return comparisons

def estimate(matrix,names,exclude=()):
    results=[];selector={}
    for name,by in matrix.items():
        filtered={pair:q for pair,q in by.items() if set(pair)!=set(exclude)}
        report,_=screen64.estimate(filtered,'fixed')
        for a in report:
            # Avoid advancing a farm increase if accompanied by large resource
            # or death losses. Require more than half of the opponent heroes.
            gate=a['priority']>0 and not a['watch'] and a['lh']>=0 and 2*a['favorable']>a['opponents']
            gate=gate and not(a['netxp']< -20 and a['netgold']< -20)
            results.append(dict(option=name,eligible=int(gate),**a))
    for h in BOTS:
        subset=[r for r in results if r['hero']==h and r['eligible']]
        selector[h]=max(subset,key=lambda s:s['priority'])['option'] if subset else names[0]
    return selector,results

def calculate(paired,names):
    mat=collapse(paired,names)
    chosen,rank=estimate(mat,names)
    # Omit every game of a hero pairing, jointly in both orientations, then
    # evaluate that selection on the omitted pairing only. No mixed seat reuse.
    scores=[];picks=[];votes=Counter()
    for h,b in itertools.combinations(BOTS,2):
        chosen_fold,_=estimate(mat,names,(h,b))
        for target,other in ((h,b),(b,h)):
            arm=chosen_fold[target]
            votes[target,arm]+=1
            part=[arms for key,arms in paired.items() if key[:2]==(target,other)]
            assert part
            diff=np.mean([screen64.sample(q[arm])-screen64.sample(q[names[0]]) for q in part],axis=0)
            picks.append(dict(hero=target,opponent=other,pick=arm,observations=len(part)))
            scores.append(dict(**picks[-1],**{k:round(float(v),6) for k,v in zip(METRICS,diff)}))
    # A candidate unstable under removal of a single pairing is retained as
    # a research option but not applied in the next stage.
    output={h:arm if votes[h,arm]>=3 else names[0] for h,arm in chosen.items()}
    vote_table=[dict(hero=h,raw=chosen[h],votes=votes[h,chosen[h]],decision=output[h],
                    **{'wins_'+q:votes[h,q] for q in names}) for h in BOTS]
    for r in rank:
        r.update(folds=votes[r['hero'],r['option']],used=int(output[r['hero']]==r['option']))
    return output,rank,scores,vote_table

def assessment(paired,names,picks,scores):
    summary=[];opponents=[]
    for k in [*names,'personal']:
        for h in [*BOTS,'all']:
            subset=[a[picks[key[0]] if k=='personal' else k] for key,a in paired.items() if h in (key[0],'all')]
            q=np.stack([screen64.sample(r) for r in subset]).mean(axis=0)
            report=dict(variant=k,hero=h,n=len(subset),median=median(r['lh'] for r in subset),
                        at25=round(mean(r['lh']>=25 for r in subset),4),at30=round(mean(r['lh']>=30 for r in subset),4))
            summary.append(dict(**report,**{f:round(float(x),5) for f,x in zip(METRICS,q)}))
            if h=='all':print(k,'n, mean LH, deny, gold margin, xp margin, objective',
                    len(subset),*[round(float(q[METRICS.index(f)]),2) for f in ('lh','deny','netgold','netxp','objective')])
        for opp in names:
            v=[screen64.sample(a[picks[key[0]] if k=='personal' else k])-screen64.sample(a[names[0]]) for key,a in paired.items() if key[3]==opp]
            opponents.append(dict(variant=k,opponent=opp,n=len(v),
                 **{f:round(float(x),5) for f,x in zip(METRICS,np.mean(v,axis=0))}))
    print('omit-one-pair exploratory mean',*[round(mean(s[f] for s in scores),3) for f in ('lh','deny','netgold','netxp','objective')])
    return summary,opponents

def merge(actors,picks):
    # Every contender runs the same script. Copy the selected hero's values,
    # never an opponent-specific action or any postgame trace.
    control=next(iter(actors.values()))
    result=dict(source=control['source'],config={'collect':False},heroes={})
    for h,k in picks.items():result['heroes'][h]=assign(actors[k],h)
    for h in BOTS:assert assign(result,h)==assign(actors[picks[h]],h)
    return result

def report(tag):
    assert re.fullmatch('pool[a-z_0-9]{1,15}',tag)
    path=BASE/tag
    roster=json.loads((path/'pool.json').read_bytes())
    names,seed,cycles=roster['names'],roster['seed'],roster['cycles']
    actors=load(names)
    plan=json.loads((path/'plan.json').read_bytes())
    assert plan['configs']==actors
    games=design(names,seed,cycles)
    assert plan['cases']==[dict(q,match=f'{tag}-{i:04d}') for i,q in enumerate(games)]
    paired=collect(rows(tag),names,cycles)
    picks,rank,scores,table=calculate(paired,names)
    summary,opponents=assessment(paired,names,picks,scores)
    for name,records in [('ranks',rank),('folds',scores),('choices',table),('performance',summary),('adversaries',opponents)]:
        write_csv(path/(name+'.csv'),records)
    print('selected',picks,flush=True)
    candidate=merge(actors,picks)
    check(dict(proposed=candidate,control=actors[names[0]]))
    return snapshot_actor(tag,candidate,'All-pairs league on hero-balanced development games. Held-pair stability gate.',names)

def play(tag,seed,entries,cycles=1):
    assert re.fullmatch('pool[a-z_0-9]{1,15}',tag)
    names=entries.split(':');cycles=int(cycles);seed=int(seed)
    actors=load(names)
    games=design(names,seed,cycles)
    check(actors)
    path=BASE/tag;path.mkdir(exist_ok=True)
    freeze(path/'pool.json',dumps(dict(names=names,seed=seed,cycles=cycles,games=len(games),trainer=sha(Path(__file__).read_bytes()))))
    run(tag,games,actors)
    return report(tag)

def test():
    tags=['r'+str(j) for j in range(6)]
    games=design(tags,889,1)
    trial=[];blank=[]
    for n,g in enumerate(games):
        for i,x in enumerate(g['sides']):
            b=g['sides'][1-i];h=x['hero'];index=BOTS.index(h)
            baseline=18+i+index+int(b['policy'][1])-.23*BOTS.index(b['hero'])
            w=dict(match=f't{n}',hero=h,opponent=b['hero'],policy=x['policy'],foe=b['policy'],lh=baseline,
              seat=i,block=g['block'],min_delay=266.67,duration=300,initial_gold=600,first_order_gold=600,
              netxp=0,netgold=0,xp=2240,deaths=0,low_pct=2,lh3=13,kills=0,deny=4,opp_lh=21)
            blank.append(w)
            gain=4 if x['policy']==tags[1+index%4] else 0
            if x['policy']==tags[-1]:gain=10
            trial.append(dict(w,lh=baseline+gain,deaths=int(x['policy']==tags[-1])))
    for data,mode in ((blank,0),(trial,1)):
        tab=collect(data,tags,1)
        q,r,s,t=calculate(tab,tags)
        assert all(q[h]==(tags[1+i%4] if mode else tags[0]) for i,h in enumerate(BOTS))
        assert all(v['lh']==4*mode for v in s)
    assert len(games)==1080
    try:collect(trial[1:],tags,1)
    except AssertionError:pass
    else:raise AssertionError('incomplete rotation accepted')
    print('Synthetic league verified, including matched seats, nuisance cancellation, mortality gate and complete held pairs.')
if __name__=='__main__':
    op,*args=sys.argv[1:]
    {'test':test,'play':play,'report':report}[op](*args)
