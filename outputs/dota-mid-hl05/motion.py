"""Model release time from the player's own view of moving lane creeps.
Measurements are censored if the unit switches targets or a launch is unobserved."""
from forensics import games
from arena import *
import numpy as np
import csv,bisect,math,sys
HEAD='step source victim team elapsed period point aps activity cycle distance reach cosine since hp ownhp projectile'.split()
def rows_for(m,rs,d):
    for p in (0,1):
        if not d[p,'V5_MOTION']:continue
        events=co.defaultdict(list)
        for step,k,u,age,last in d[p,'V5_FIRE']:
            launch=int(step)/7.5-float(age)
            events[int(k)].append((launch,int(u)))
        seen=co.defaultdict(list)
        for row in d[p,'V5_MOTION']:
            assert len(row)==len(HEAD)
            r=dict(zip(HEAD,map(float,row)))
            seen[int(r['source'])].append(r)
        for k,entries in seen.items():
            fire=events[k]
            for j,r in enumerate(entries):
                t=r['step']/7.5
                i=bisect.bisect_left(fire,(t+.004,-1e6))
                if i==len(fire):continue
                at,target=fire[i]
                if at-t>1.82:continue
                if target!=-1 and target!=r['victim']:continue
                if any(y['victim']!=r['victim'] for y in entries[j+1:j+15] if y['step']/7.5<at-.002):continue
                out=r.copy()
                art='tower' if abs(r['team'])==2 else ('ranged' if r['reach']>320 else 'melee')
                pred=r['period']-r['elapsed']
                if pred<-.055:pred=r['point']+max(0,r['distance']-r['reach'])/325
                out.update(match=m['match'],p=p,hero=rs[p]['hero'],kind=art,prior=round(pred,4),
                    release=round(at-t,4),confirmed=int(target==r['victim']))
                yield out
def frames(label):
    file=BASE/label/'creep_clock.csv.gz'
    if file.is_file():
        data=[]
        with gzip.open(file,'rt') as f:
            for r in csv.DictReader(f):
                for k in [*HEAD,'prior','release','confirmed']:r[k]=float(r[k])
                data.append(r)
    else:
        data=[r for trip in games(label) for r in rows_for(*trip)]
        assert data
        with gzip.open(file,'wt',compresslevel=3) as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]))
            w.writeheader();w.writerows(data)
    return data
def report(a):
    print('visible samples',len(a),'matched targets',round(np.mean([r['confirmed'] for r in a]),3))
    for k in ('melee','ranged','tower'):
        q=[r for r in a if r['kind']==k]
        if not q:continue
        def summary(rows):
            if not rows:return '-'
            e=[r['prior']-r['release'] for r in rows]
            return '%d %.3f %.3f %.3f'%(len(e),np.median(e),np.mean(np.abs(e)),np.quantile(np.abs(e),.90))
        print(k,summary(q),'late starts',summary([r for r in q if r['elapsed']>r['period']+.05]),
              'normal',summary([r for r in q if r['elapsed']<r['period']-.05]))
        for activity,count in co.Counter(int(r['activity']) for r in q).most_common(6):
            s=[r for r in q if int(r['activity'])==activity]
            print(k,activity,summary(s),*[round(float(np.median([r[n] for r in s])),3) for n in ['cycle','release','period','point','aps','reach']])
if __name__=='__main__':report(frames(sys.argv[1]))
