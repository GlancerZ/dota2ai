"""A crossed self-play design. Both agents change independently. Each hero matchup
includes four sign combinations on each side. A player's signed response therefore
holds the opponent's exact parameters and side constant. No simulator involved.
Use a regularized common response, a near/far offset and hero-specific corrections.
Fit on complete training generations only and send the result to fresh paired games."""
from champions import *
from collections import defaultdict,Counter
from statistics import mean
import numpy as np
import itertools,contextlib,math,csv,sys
SCORES='objective grade lh deny lh3 netgold netxp opp_lh deaths low_pct xp kills'.split()
def objective(r):
    g=grade(r)
    return [.66*g+.34*r['lh'],g]+[r[k] for k in SCORES[2:]]
def limits(key,p):
    if key in ('cast','guard','path','timing'):return bounds_for(key,p)
    allowed={**bounds_for('path',p),**bounds_for('guard',p),**bounds_for('timing',p),**bounds_for('cast',p)}
    profiles={'farm':'etaBias early earlyDn reach miss pressure reserve patience retry follow',
        'combat':'trade draw flee edgeHp poke nuke spend bold standoff kite close',
        'lane':'early earlyDn reserve pressure prep follow trade nuke poke rangeValue',
        'space':'prep offset draw close standoff soft edgeHp kite flee trade guardGap',
        'joint':'early earlyDn pressure reserve reach close prep nuke rangeValue trade poke guardGap'}
    assert key in profiles
    return {k:allowed[k] for k in profiles[key].split()}
def schema(p,b):
    start=normalize(p,b);keys=sorted(b)
    low,high,std=[np.asarray([b[k][ix] for k in keys]) for ix in (2,3,1)]
    initial=np.asarray([[assign(start,h).get(k,b[k][0]) for k in keys] for h in BOTS])
    assert np.all(initial>=low) and np.all(initial<=high) and np.all(std>0)
    return keys,initial,low,high,std
def write_params(p,keys,mat):
    q=copy.deepcopy(p)
    for h,v in zip(BOTS,mat):
        field=q['heroes'].setdefault(h,{})
        for k,x in zip(keys,v):field[k]=round(float(x),5)
    return q
def id_name(block,player,sign):
    assert sign in (-1,1)
    return ('p' if sign>0 else 'm')+f'{block:02d}_{player}'
def design(center,low,high,span,base,epoch,actor,keys,spread=.86):
    rng=np.random.default_rng(base+413*epoch)
    matches=[];actors={};used=set()
    # Five independent contrasts per hero, orthogonal before clipping.
    dirs={}
    for j,h in enumerate(BOTS):
        random,_=np.linalg.qr(rng.normal(size=(len(keys),len(keys))))
        assert len(keys)>=5
        opp=[n for n in range(6) if n!=j];rng.shuffle(opp)
        for k,n in enumerate(opp):dirs[j,n]=np.clip(random[k]*math.sqrt(len(keys)),-1.45,1.45)
    factor=spread*max(.54,.926**epoch)
    for block,(a,b) in enumerate(itertools.combinations(range(6),2)):
        for h,other in [(a,b),(b,a)]:
            for u in [-1,1]:
                z=center.copy()
                z[h]=np.clip(center[h]+span*factor*u*dirs[h,other],low,high)
                name=id_name(block,h,u)
                actors[name]=write_params(actor,keys,z)
        for u,v in itertools.product([-1,1],repeat=2):
            for left,right,i,j in ((a,b,u,v),(b,a,v,u)):
                seed=base+epoch*1000+len(matches)
                s=fixture(BOTS[left],BOTS[right],id_name(block,left,i),id_name(block,right,j),seed,block)
                assert seed not in used;used.add(seed);matches.append(s)
    rng.shuffle(matches)
    assert len(matches)==120 and len(actors)==60
    return matches,actors
def outcomes(games,actors,data,epoch,keys,span):
    expected=Counter((g['seed'],j,w['hero'],w['policy']) for g in games for j,w in enumerate(g['sides']))
    assert expected==Counter((r['seed'],r['seat'],r['hero'],r['policy']) for r in data)
    bins=defaultdict(list)
    for x in data:bins[x['block'],BOTS.index(x['hero'])].append(x)
    assert len(bins)==30 and all(len(v)==8 for v in bins.values())
    rows=[]
    for (block,h),entries in sorted(bins.items()):
        name=BOTS[h]
        # Within a quadrant, fix the opponent's full policy and our seat.
        pairs=defaultdict(dict)
        for u in entries:
            sign=1 if u['policy'].startswith('p') else -1
            cell=u['seat'],u['foe']
            assert sign not in pairs[cell] and u['policy']==id_name(block,h,sign)
            pairs[cell][sign]=u
        assert len(pairs)==4 and all(set(v)=={-1,1} for v in pairs.values())
        deltas=[];vd=[]
        for pair in pairs.values():
            x,y=pair[1],pair[-1]
            assert x['opponent']==y['opponent']
            deltas.append(np.array(objective(x))-np.array(objective(y)))
            vec=lambda r:np.array([assign(actors[r['policy']],name)[k] for k in keys])
            vd.append((vec(x)-vec(y))/span)
        assert np.allclose(vd,vd[0])
        response=np.mean(deltas,axis=0)
        record=dict(epoch=epoch,block=block,hero=name,opponent=entries[0]['opponent'],pairs=4,
                  agreement=sum(q[0]>0 for q in deltas),se=round(float(np.std(np.array(deltas)[:,0],ddof=1)/2),5))
        record.update({k:round(float(v),6) for k,v in zip(SCORES,response)})
        record.update({'dx_'+k:round(float(v),7) for k,v in zip(keys,vd[0])})
        rows.append(record)
    return rows
def contrasts():
    eye=np.eye(6)
    # +/- labels constrain offsets to be relative to the equally weighted global location.
    far=np.asarray([1 if h in RANGED else -1 for h in BOTS])
    return np.column_stack([np.ones(6),far,eye])
def resolve(history,keys,epoch):
    code=contrasts()
    who=np.array([BOTS.index(r['hero']) for r in history]);K=len(keys)
    x=np.asarray([[r['dx_'+k] for k in keys] for r in history])
    design=(code[who,:,None]*x[:,None,:]).reshape(len(history),-1)
    y=np.clip([r['objective'] for r in history],-10,10)
    ages=epoch-np.array([r['epoch'] for r in history])
    assert np.all(ages>=0)
    reliability=np.asarray([min(1.,4.8/(1.8+r['se'])) for r in history])
    w=(.765**ages)*reliability
    # Regularize offsets more than the common response. Clip single noisy blocks.
    norm=np.diag(np.repeat([28.,69.,*([103.]*6)],K))
    block=np.array([r['block'] for r in history])
    assert set(block)==set(range(15))
    def fit(ok):
        a=design[ok];b=y[ok];wt=w[ok]
        solve=lambda u:np.linalg.solve((a.T*u)@a+norm,(a.T*u)@b)
        beta=solve(wt)
        residual=np.abs(b-a@beta)
        final=solve(wt*np.minimum(1,3.9/np.maximum(.01,residual)))
        return final
    beta=fit(np.ones(len(x),dtype=bool))
    slopes=code@beta.reshape(len(code[0]),K)
    held=np.zeros(len(x));variants=[]
    for i in range(15):
        z=fit(block!=i);held[block==i]=design[block==i]@z
        variants.append(code@z.reshape(len(code[0]),K))
    sd=np.std(np.asarray(variants),axis=0)*np.sqrt(14.)
    # Downweight unstable signs. Never inflate a tiny slope to a full-sized step.
    conservative=slopes/(1+(.68*sd/(.075+np.abs(slopes)))**2)
    summary=dict(n=len(history),mae=float(np.mean(np.abs(held-y))),neutral=float(np.mean(np.abs(y))),
        same_sign=float(np.mean(held*y>0)),latest_mae=float(np.mean(np.abs(held-y)[ages==0])),
        latest_neutral=float(np.mean(np.abs(y)[ages==0])))
    return conservative,slopes,sd,summary
def update(history,center,keys,epoch,low,high,span,initial,alpha):
    shrink,slopes,sd,info=resolve(history,keys,epoch)
    scales=np.maximum(.29,np.sqrt(np.mean(shrink**2,axis=1)))[:,None]
    move=alpha*np.clip(shrink/scales,-1.45,1.45)*span
    # Hard box plus moderate trust region relative to the verified parent.
    reach=np.minimum(1.78,1.04+.19*epoch)
    new=np.round(np.clip(center+move,np.maximum(low,initial-span*reach),np.minimum(high,initial+span*reach)),5)
    ledger=[]
    for h,hero in enumerate(BOTS):
        for j,k in enumerate(keys):
            ledger.append(dict(epoch=epoch,hero=hero,term=k,before=float(center[h,j]),after=float(new[h,j]),
                gradient=round(float(slopes[h,j]),6),uncertainty=round(float(sd[h,j]),6),
                adjustment=round(float(shrink[h,j]),6),units=round(float((new[h,j]-center[h,j])/span[j]),5)))
    return new,ledger,info
def train(base,tag,key,seed,rounds=4,checks=2,alpha=.31,spread=.86):
    assert re.fullmatch('[a-z][a-z_0-9]{1,20}',tag)
    seed,rounds,checks,alpha,spread=int(seed),int(rounds),int(checks),float(alpha),float(spread)
    assert 1<=rounds<=18 and 0<=checks<=4 and .05<=alpha<=.65 and .35<=spread<=1.3
    actor=retrieve(base);b=limits(key,actor)
    keys,initial,low,high,span=schema(actor,b)
    path=LEARN/tag;path.mkdir(exist_ok=True)
    freeze(path/'trainer.py',Path(__file__).read_text())
    spec=dict(start=base,task=key,seed=seed,rounds=rounds,checks=checks,alpha=alpha,spread=spread,
        keys=keys,initial=initial.tolist(),bounds=b,formula='0.66 grade + 0.34 LH',contrasts=contrasts().tolist())
    freeze(path/'design.json',dumps(spec))
    center=initial.copy();history=[];changes=[];summary=[]
    for epoch in range(rounds):
        games,actors=design(center,low,high,span,seed,epoch,actor,keys,spread)
        label=f'{tag}_g{epoch:02d}'
        check({k:actors[k] for k in list(actors)[:2]})
        print('crossed block',label,'120 games',flush=True)
        with (path/('play%02d.log'%epoch)).open('a') as f,contextlib.redirect_stdout(f):
            data=run(label,games,actors)
        pair=outcomes(games,actors,data,epoch,keys,span)
        history+=pair
        center,book,info=update(history,center,keys,epoch,low,high,span,initial,alpha)
        changes+=book
        profile=write_params(actor,keys,center)
        means={k:round(mean(r[k] for r in data),5) for k in 'lh lh3 deny xp deaths kills low_pct'.split()}
        metrics=dict(epoch=epoch,tag=label,**means,**info);summary.append(metrics)
        write_csv(path/'effects.csv',history);write_csv(path/'updates.csv',changes);write_csv(path/'learning.csv',summary)
        freeze(path/('generation%02d.json'%epoch),dumps(dict(candidate=profile,report=metrics,source=sha((BASE/label/'plan.json').read_bytes()))))
        print('refit',label,means,'held out pairs MAE',round(info['mae'],3),'vs',round(info['neutral'],3),flush=True)
    snapshot_actor(tag,profile,'Crossed 2 by 2 self-play with shared, range and hero effects for '+key,[base])
    if checks:matched(actor,profile,tag+'_check',seed+60000,n=checks)
    return profile
def test():
    base=retrieve('paired_air')
    for typ in ['farm','joint','cast','guard','path','combat','space','lane']:
        keys,initial,low,high,span=schema(base,limits(typ,base))
        cases,actors=design(initial,low,high,span,20400000,0,base,keys)
        assert len(cases)==len(set(v['seed'] for v in cases))==120
        assert all((q>=low-.00001).all() and (q<=high+.00001).all() for q in
            [np.array([assign(v,'puck')[k] for k in keys]) for v in actors.values()])
    keys,initial,low,high,span=schema(base,limits('farm',base))
    history=[];center=initial.copy()
    for epoch in range(4):
        cases,actors=design(center,low,high,span,20400000,epoch,base,keys)
        data=[];control=[]
        for m in cases:
            for j,v in enumerate(m['sides']):
                foe=m['sides'][1-j];id=BOTS.index(v['hero']);k=v['policy'];h=v['hero']
                z=assign(actors[k],h);other=assign(actors[foe['policy']],foe['hero'])
                # Vary nuisance opponent and seat effects sharply. Their signed
                # effect must cancel when a player's own policy is a no-op.
                st=20+2*id+4*j-7*other['pressure']
                rec=dict(v,seat=j,block=m['block'],seed=m['seed'],foe=foe['policy'],opponent=foe['hero'],
                  lh=st,lh3=10,deny=4,opp_lh=15,xp=2000,low_pct=6,deaths=0,kills=0,netgold=0,netxp=0)
                control.append(rec)
                data.append(dict(rec,lh=st+14*z['early']-10*z['earlyDn']+(13 if h in RANGED else -13)*z['pressure']))
        assert all(abs(r['objective'])<1e-7 for r in outcomes(cases,actors,control,epoch,keys,span))
        history+=outcomes(cases,actors,data,epoch,keys,span)
        center,_,info=update(history,center,keys,epoch,low,high,span,initial,.31)
    assert np.all(center[:,keys.index('early')]>initial[:,keys.index('early')])
    assert np.all(center[:,keys.index('earlyDn')]<initial[:,keys.index('earlyDn')])
    for i,h in enumerate(BOTS):
        j=keys.index('pressure')
        assert (center[i,j]-initial[i,j])*(1 if h in RANGED else -1)>0
    assert info['mae']<info['neutral']
    check({k:actors[k] for k in list(actors)[:3]})
    print('Synthetic test only. Opponent-only effects canceled. Both role slopes and shared directions passed.')
if __name__=='__main__':
    if sys.argv[1]=='test':test()
    elif sys.argv[1]=='learn':train(*sys.argv[2:])
    else:raise ValueError('test or learn')
