"""Recover actual spell impact times by joining already-seen low-HP targets to server telemetry.
The collector has no path to a bot. Dying before impact censors the target and is
counted separately in arc.py. Only unique visual joins are used.
"""
from arc import *
from forensics import games
import numpy as np
def clocks(spec,pair,d):
    index=co.defaultdict(list)
    for v in d[-1,'OB_FRAME']:
        tick,e,team,h,x,y=map(int,v)
        index[tick,team].append((e,h,x,y))
    for p,row in enumerate(pair):
        start=round(teamclock(d,p)*30)
        views=co.defaultdict(list)
        for s in d[p,'V5_C']:
            if s[2]=='5':views[int(s[0])].append(s)
        ability=d[p,'OB_SPELL']
        for a in link(row,d):
            if not a['cast']:continue
            step=a['step'];key=a['tech'];name=TECH.get(key)
            for q in views[step]:
                t=start+step*4
                h,x,y=map(int,q[3:6]);r=float(q[6]);dm=float(q[7])
                ids=set()
                for k in [t,t-1,t+1]:
                    for e,b,l,m in index[k,3-p]:
                        if abs(b-h)<=1 and (x-l)**2+(y-m)**2<=16**2:ids.add(e)
                if len(ids)!=1:continue
                e=next(iter(ids))
                hit=next((v for v in ability if int(v[1])==e and v[5]==name and a['time']+.24<=float(v[0])<=a['time']+3.7),None)
                if hit is None:continue
                dt=round(float(hit[0])-a['time'],4)
                warm,v={'arrow':(1.07,3000),'orb':(.15,750),'breathe':(.25,1030),'pulse':(.037,1200),
                    'rift':(.13,1e6),'fist':(.12,1300)}.get(key,(.58,1e6))
                pred=8/30+warm+r/v
                yield dict(match=row['match'],hero=row['hero'],step=step,tech=key,dist=r,act=a['lead'],
                    dt=dt,eta=round(pred,3),diff=round(dt-pred,4),from_cast=round(dt-a['lead'],4),
                    h=h,left=float(hit[3]),dmg=float(hit[4]),auto=dm,ratio=round(float(hit[4])/max(1,dm),3),
                    hit=int(float(hit[3])<=float(hit[4])+.01),p=a['p'])
def summary(a):
    print('ability n delay delta q25 q75 fromCast distance physicalRatio')
    for k in sorted(set(r['tech'] for r in a)):
        q=[r for r in a if r['tech']==k]
        print(k,len(q),round(st.median(r['dt'] for r in q),3),*[round(float(v),3) for v in np.quantile([r['diff'] for r in q],[.5,.25,.75])],
            *[round(st.median(r[n] for r in q),3) for n in ['from_cast','dist','ratio']])
def measure(label,save=True):
    a=[r for args in games(label) for r in clocks(*args)]
    if a and save:write_csv(BASE/label/'castclock.csv',a)
    return a
if __name__=='__main__':summary([r for label in sys.argv[1:] for r in measure(label)])
