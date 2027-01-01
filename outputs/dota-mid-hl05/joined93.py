"""Apply identical-policy checks before pooling the fixed-opponent timing
experiments. The 19- and 35-term uncorrected arms have different training
sets and are excluded. This is development analysis only."""
from champions import *
import fusion83,screen64
from collections import defaultdict
import csv,sys
import numpy as np
PANELS=('duel75','rematch87')
FAST=['void_spirit','puck','ember_spirit']
SCORES=screen64.MEASURES+['at25','at30','balanced','advantages']
def metrics(r):
    return np.r_[screen64.sample(r),r['lh']>=25,r['lh']>=30,r['lh']>=25 and r['deny']>=4 and not r['deaths'],
        r['netgold']>0 and r['netxp']>0]
def collect():
    batches=[json.loads((BASE/tag/'plan.json').read_bytes()) for tag in PANELS]
    for role,name in [('reference','levelup'),('trial','duel75new'),('rival','levelup')]:
        p=retrieve(name);digest=sha(configuration(p['source']).encode())
        assert all(b['configs'][role]==p and b['sources'][p['source']]==digest for b in batches)
    mat=defaultdict(dict)
    for r in rows(*PANELS):
        if r['policy'] not in ('reference','trial'):continue
        assert r['foe']=='rival' and r['duration']==300 and r['initial_gold']==r['first_order_gold']==600
        key=r['hero'],r['opponent'],r['seat'],r['label'],r['block']
        assert r['policy'] not in mat[key]
        mat[key][r['policy']]=metrics(r)
    pairs=defaultdict(list)
    assert len(mat)==180
    for key,rec in sorted(mat.items()):pairs[key[:2]].append([rec['trial'],rec['reference']])
    assert len(pairs)==30 and {len(v) for v in pairs.values()}=={6}
    return pairs
def analyze():
    pairs=collect();out=[]
    for label in ('all',*BOTS):
        z=np.asarray([p for (hero,_),p in pairs.items() if label in ('all',hero)])
        a,b=z[:,:,0],z[:,:,1]
        diff=(a-b).mean(axis=1)
        rng=np.random.default_rng(413)
        sample=rng.integers(0,len(z),(10000,len(z)))
        lower,upper=np.quantile(diff[sample].mean(axis=1),[.025,.975],axis=0)
        for j,k in enumerate(SCORES):
            row=dict(hero=label,n=len(z)*6,metric=k,trial=round(float(a[:,:,j].mean()),5),
                 reference=round(float(b[:,:,j].mean()),5),diff=round(float(diff[:,j].mean()),5),
                 lo=round(float(lower[j]),5),hi=round(float(upper[j]),5),positive=int((diff[:,j]>0).sum()))
            if label=='all' and k in ('lh','objective','deny','opp_lh','netgold','netxp','at25','at30','balanced'):print(*row.values())
            out.append(row)
    write_csv(HERE/'analysis'/'paired93.csv',out)
    return out
def candidate():
    analyze()
    prior=list(csv.DictReader((HERE/'analysis'/'screen_repeat_clock.csv').open()))
    grid={r['hero']:r for r in prior if r['experiment']=='+'.join(PANELS)}
    check2={r['hero']:r for r in prior if r['experiment']==PANELS[-1] and r['first']=='trial' and r['second']=='reference'}
    assert set(grid)==set(check2)==set(BOTS)
    def positive(r):
        return float(r['priority'])>0 and not int(r['watch']) and int(r['favorable'])>=4 and float(r['lh'])>0
    shortlist=[h for h in BOTS if positive(grid[h]) and positive(check2[h])]
    assert shortlist==FAST
    pieces=[{'add':'duel75new','from':'levelup','heroes':shortlist}]
    q=fusion83.plan('trio93','levelup',pieces,'Two timing comparisons supported the correction on Void Spirit, Puck and Ember Spirit.',
        forest='creep_race_corr')
    assert q==fusion83.rebuild('trio93')
    for h in BOTS:
        if h in FAST:assert assign(q,h)==assign(retrieve('duel75new'),h)
        else:assert assign(q,h)==dict(assign(retrieve('levelup'),h),race=0)
    return q
if __name__=='__main__':
    {'test':collect,'report':analyze,'create':candidate}[sys.argv[1]]()
