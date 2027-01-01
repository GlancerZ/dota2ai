"""Spell decisions and realized outcomes for visible lane creeps.
Censored unexecuted casts or ambiguous entity joins are never labeled as misses."""
from forensics import games
from arena import *
from score import write_csv,teamclock
import arc,sys,csv,statistics as st
import numpy as np
COLUMNS='uid h x y dmg left d eta pre raw post slope first n air speed cd selected ranged hero_hit along extra ratio'.split()
def view(case,pair,d):
    snap=co.defaultdict(list)
    for step,unit,team,h,x,y in d[-1,'OB_FRAME']:
        snap[int(step),int(team)].append(tuple(map(int,[unit,h,x,y])))
    ends=co.defaultdict(list)
    for p in (-1,0,1):
        for q in d[p,'OB_END']:ends[int(q[1])].append((float(q[0]),p,int(q[4])))
    for u in ends:ends[u].sort()
    for p in range(2):
        start=teamclock(d,p);r=pair[p]
        casts={(k['step'],k['tech']):k for k in arc.link(r,d)}
        touched=co.defaultdict(list)
        for t,eid,w,h,amount,ability in d[p,'OB_SPELL']:
            if w=='-1':touched[int(eid),ability].append((float(t),int(h),float(amount)))
        for a in d[p,'V5_AIM']:
            step,tech=int(a[0]),a[1]
            assert len(a)==len(COLUMNS)+2
            features=dict(zip(COLUMNS,map(float,a[2:])))
            f=features
            k=casts[step,tech]
            if not k['cast']:continue
            t=start+step/7.5
            ids=set()
            for delta in (0,1,-1):
                for unit,h,x,y in snap[round(30*t)+delta,3-p]:
                    if abs(h-f['h'])<=1 and (f['x']-x)**2+(f['y']-y)**2<16**2:ids.add(unit)
            if len(ids)!=1:continue
            unit=next(iter(ids));cast=t+k['lead']
            if cast+max(.22,f['eta']-k['lead'])>case['duration']-.07:continue
            fired=next((v for v in touched[unit,arc.TECH[tech]] if cast-.012<=v[0]<cast+3.15),None)
            end=next((z for z in ends[unit] if t-.01<z[0]),None)
            hit=int(fired is not None)
            kill=int(hit and end and end[1]==p and end[2]!=-1 and abs(end[0]-fired[0])<.003) if end else 0
            prediction=int(1<f['left']<=.995*f['dmg'])
            if kill:result='cs'
            elif end and end[0]<t+f['eta']+.15 and not hit:result='denied' if end[1]==1-p else 'gone'
            elif hit:result='early'
            else:result='miss'
            yield dict(match=case['match'],seat=p,hero=r['hero'],policy=r['policy'],step=step,tech=tech,
                **features,unit=unit,cs=kill,predicted=prediction,result=result,hit=hit,
                contact=round(fired[0]-t,4) if fired else -1,remaining=fired[1] if fired else -1,
                amount=fired[2] if fired else -1,death=round(end[0]-t,4) if end else -1)
def load(label):
    f=BASE/label/'aim.csv'
    if f.exists():
        records=list(csv.DictReader(open(f)))
        for r in records:
            for k in [*COLUMNS,'death','contact','amount']:r[k]=float(r[k])
            for k in ['seat','step','unit','remaining','cs','predicted','hit']:r[k]=int(r[k])
        return records
    a=[r for u in games(label) for r in view(*u)]
    if a:write_csv(f,a)
    return a
def report(a):
    print('ability captured expected cs% early death deny miss predicted_hit_other')
    for k in ['all']+list(arc.TECH):
        u=[r for r in a if k=='all' or r['tech']==k]
        predicted=[r for r in u if r['predicted']]
        if not predicted:continue
        issues=co.Counter(r['result'] for r in predicted)
        print(k,len(u),len(predicted),*[round(100*issues[key]/len(predicted),2) for key in ['cs','early','gone','denied','miss']],
            sum(r['cs'] for r in u if not r['predicted']))
if __name__=='__main__':report([r for k in sys.argv[1:] for r in load(k)])
