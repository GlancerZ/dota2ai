"""A conservative development shortlist for independent confirmation, not a formal
test. Collapse repeated games within each opponent pairing. Partially pool estimated
policy effects across heroes with stronger regularization for personal departures.
No access to frozen or economy cohorts. Never refit an incumbent in this file."""
from champions import *
import csv,sys
from collections import defaultdict,Counter
from statistics import mean
import numpy as np
MEASURES='objective lh deny lh3 opp_lh netgold netxp deaths low_pct xp hp_low grade'.split()
# Common, own attack type and hero-specific prior scales in objective points.
PRIOR=(.70,.56,.73)
def sample(r):
    v=grade(r)
    return np.array([.66*v+.34*r['lh'],r['lh'],r['deny'],r['lh3'],r['opp_lh'],r['netgold'],
        r['netxp'],r['deaths'],r['low_pct'],r['xp'],int(r['lh']<16),v])
def matched_data(tags,one,two):
    assert tags and one!=two
    paired=defaultdict(dict);seen=set();controls=set()
    for tag in tags:
        assert not tag.startswith(('exam','stress','extended','probe','sip','north','river','pilot','supply','economic','skill','choice','spend58'))
        assert (BASE/tag/'summary.csv').is_file()
        for r in rows(tag):
            if r['policy'] not in (one,two):continue
            assert r['duration']==300 and r['min_delay']>=266.5
            assert r.get('initial_gold',600)==r.get('first_order_gold',600)==600
            i=(tag,r['block'],r['seat'],r['hero'],r['opponent'])
            assert r['policy'] not in paired[i]
            paired[i][r['policy']]=r
            seen.add(r['match']);controls.add(r['foe'])
    assert paired and all(len(v)==2 for v in paired.values())
    kind='direct' if controls=={one,two} else 'fixed'
    assert len(seen)==len(paired)*(1 if kind=='direct' else 2)
    by=defaultdict(list)
    for key,q in sorted(paired.items()):
        a,b=q[one],q[two]
        assert a['seat']==b['seat'] and a['hero']==b['hero'] and a['opponent']==b['opponent']
        assert (a['foe']==two and b['foe']==one) if kind=='direct' else (a['foe']==b['foe'])
        by[(a['hero'],a['opponent'])].append(sample(a)-sample(b))
    return kind,by
def estimate(by,kind):
    names=[h for h in BOTS if any(h==k[0] for k in by)]
    n=len(names)
    hix=np.eye(n)
    far=np.array([1 if h in RANGED else -1 for h in names])
    b=np.column_stack([np.ones(n),far,hix])
    # If only one class is observed, no independent information about that spread.
    if len(set(far))==1:b[:,1]=0.
    if n==1:b[:,2:]=0.
    precision=np.diag(1./np.square([PRIOR[0],PRIOR[1],*([PRIOR[2]]*n)]))
    x=[];errors=[];y=[];plan=[]
    for h in names:
        sel=[q for q in by if q[0]==h]
        vals=[np.array(by[g]) for g in sel]
        assert len(set(len(a) for a in vals))==1
        z=np.stack(vals)
        diffs=z.mean(axis=1)
        v=diffs.mean(axis=0)
        # Floor noisy dispersions by within-matchup variance and by a two-point
        # difference SD. Direct order comparisons also change the rival program.
        dfac=1.18 if kind=='direct' else 1.
        floor=max(2.,float(z[:,:,0].std(axis=1,ddof=1).mean())) if z.shape[1]>1 else 2.8
        se=max(floor/np.sqrt(z.shape[0]*z.shape[1]),
               float(diffs[:,0].std(ddof=1)/np.sqrt(len(sel))) if len(sel)>1 else 0.)*dfac
        x.append(b[names.index(h)]);errors.append(se);y.append(v[0])
        plan.append((h,z,v,sel,diffs))
    x=np.asarray(x);sigma=np.asarray(errors);w=1./sigma**2
    def fit(ignore=()):
        use=np.asarray([i not in ignore for i in range(n)])
        d=x[use];weights=w[use]
        cov=np.linalg.inv(precision+(d.T*weights)@d)
        return b@cov@(d.T*weights)@np.array(y)[use],np.sqrt(np.diag(b@cov@b.T))
    effect,spread=fit()
    reports=[];long=[]
    for i,(h,z,delta,groups,diffs) in enumerate(plan):
        inherited=fit([i])[0][i]
        q=dict(hero=h,n=len(z)*z.shape[1],opponents=len(groups),favorable=int((diffs[:,0]>0).sum()),
            raw_se=round(float(sigma[i]),4),pooled=round(float(effect[i]),4),spread=round(float(spread[i]),4),
            inherited=round(float(inherited),4),priority=round(float(effect[i]-.48*spread[i]),4))
        q.update({k:round(float(v),4) for k,v in zip(MEASURES,delta)})
        q['watch']=int(q['deaths']>.055 or q['netgold']<-90 or q['netxp']<-90 or q['lh']<-.45)
        reports.append(q)
        for j,g in enumerate(groups):
            long.append(dict(hero=h,opponent=g[1],n=z.shape[1],**{k:round(float(v),5) for k,v in zip(MEASURES,diffs[j])}))
    return reports,long
def analysis(desc):
    tag,one,two=(desc.split(':') if ':' in desc else [desc,'child','parent'])
    kind,values=matched_data(tag.split('+'),one,two)
    report,pairs=estimate(values,kind)
    def label(a):return [dict(experiment=tag,first=one,second=two,contest=kind,**r) for r in a]
    return label(report),label(pairs)
def compare(name,*labels):
    assert labels and len(set(labels))==len(labels) and re.fullmatch('[a-z0-9_]+',name)
    reports=[];units=[]
    for desc in labels:
        report,pairs=analysis(desc);reports+=report;units+=pairs
        print(desc,' '.join('%s%+.2f%s'%(r['hero'][:2],r['priority'],'!' if r['watch'] else '') for r in report))
    write_csv(HERE/'analysis'/('screen_'+name+'.csv'),reports)
    write_csv(HERE/'analysis'/('pairs_'+name+'.csv'),units)
def test():
    a,b=analysis('phase32:react:trial')
    assert len(a)==1 and a[0]['lh']==1.175 and a[0]['n']==40 and a[0]['inherited']==0.
    assert sum(x['n'] for x in b)==40
    first,second=analysis('flight14+air_again')
    assert len(first)==6 and all(r['n']==30 for r in first) and len(second)==30
    assert round(mean(r['lh'] for r in first),3)==.75
    flipped,_=analysis('flight14+air_again:parent:child')
    for r,q in zip(first,flipped):
        for k in ('pooled','inherited','lh','grade','netgold'):assert r[k]==-q[k]
    print('Paired ordering, reverse labels, matching and indexing passed.')
if __name__=='__main__':
    if sys.argv[1]=='test':test()
    else:compare(*sys.argv[1:])
