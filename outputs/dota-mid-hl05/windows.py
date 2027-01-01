"""Counterfactual timing labels from engine snapshots. No server-side state enters a live decision.
Predicted free-swing labels are diagnostic targets, not observed win or kill counts.
"""
from forensics import games,records
from score import *
from arena import HERE,BASE
import sys,bisect
def extract(m,pair,d):
    snapshots=co.defaultdict(list);life={};ends=co.defaultdict(list);damage=co.defaultdict(list)
    for s in d[-1,'OB_FRAME']:
        t,eid,team,h,x,y=map(int,s)
        snapshots[t,team].append((eid,h,x,y))
        life[t,eid,team]=h
    for pid in (-1,0,1):
        for x in d[pid,'OB_END']:
            t,unit,team=round(float(x[0])*30),int(x[1]),int(x[2])
            ends[unit,team].append((t,pid,int(x[4])))
        if pid<0:continue
        for x in d[pid,'OB_DAMAGE']:
            t,unit,team=round(30*float(x[0])),int(x[1]),int(x[2])
            damage[unit,team,pid].append((t,int(x[3]),int(x[5])))
    for e in ends.values():e.sort()
    attempts={(r['p'],r['step'],r['uid']):r for r in records(m,pair,d)}
    for p in (0,1):
        views=d[p,'V5_C']
        if not views:continue
        start=round(30*teamclock(d,p));cache={}
        for x in views:
            step,uid,k,h,x0,y0,dist,dmg,eta,pre,raw,post,slope,air,first,n,risk,extra,hp,ok,zdelta,cd=map(float,x)
            step,uid,k=int(step),int(uid),int(k)
            if not ok or eta>1.98 or h>230:continue
            team=3-p if k==5 else 2+p
            t=start+step*4
            possible=set()
            for j in (0,1,-1):
                for entity,height,px,py in snapshots[t+j,team]:
                    if abs(height-h)<=1 and (x0-px)**2+(y0-py)**2<=16**2:
                        possible.add(entity)
            if len(possible)!=1:continue
            eid=next(iter(possible))
            if uid in cache and cache[uid]!=eid:continue
            cache[uid]=eid
            att=attempts.get((p,step,uid))
            if att and 'entity' in att and att['entity']!=eid:continue
            a=math.floor(t+30*eta+.5)
            if a>m['duration']*30:continue
            deaths=next((x for x in ends[eid,team] if x[0]>t),None)
            own=next((x for x in damage[eid,team,p] if x[0]>t),None)
            def observe(arrival):
                # Censor windows with our own intervening damage rather than treating it as natural attrition.
                # Use damage-filter health only close to an actual hit by the same player.
                if own and own[0]<=arrival+1 and (not deaths or own[0]<=deaths[0]):
                    if own[2]==-1 and abs(own[0]-arrival)<=2:return own[1]
                    return None
                if deaths and deaths[0]<=arrival:
                    return 0 if deaths[1]!=p else None
                for j in (0,-1,1):
                    if (arrival+j,eid,team) in life:return life[arrival+j,eid,team]
                return None
            target=observe(a);after=observe(a+4)
            if target is None:continue
            label=0 if target<=0 else 1 if target<=dmg else 2
            row=dict(match=m['match'],hero=pair[p]['hero'],player=p,step=step,uid=uid,kind=k,
                ranged=int(pair[p]['hero'] in ('windrunner','puck','nevermore') or
                    (pair[p]['hero']=='dragon_knight' and any(float(q[0])*7.5<=step and q[1]=='1' for q in d[p,'CS_MODE']))),
                hp=h,dmg=dmg,eta=eta,pre=pre,raw=raw,post=post,slope=slope,air=air,first=first,n=n,risk=risk,
                extra=extra,hero_hp=hp,elevation=zdelta,distance=dist,z=(h-.76*raw-.24*slope*eta)/dmg,
                aim=target,next=after if after!=None else -1,label=label,
                actual=att.get('result','none') if att else 'none')
            yield row
def load(label):
    folder=BASE/label
    for case,rows,d in games(label):yield from extract(case,rows,d)
def statistics(label,out=None):
    a=list(load(label))
    counts=co.Counter(r['label'] for r in a)
    print(label,len(a),counts,'matched eligible shots',co.Counter(r['actual'] for r in a if r['actual']!='none'))
    if out and a:
        cols=list(a[0])
        with gzip.open(out,'wt') as f:
            w=csv.DictWriter(f,fieldnames=cols)
            w.writeheader();w.writerows(a)
    return a
if __name__=='__main__':
    for label in sys.argv[1:]:statistics(label,HERE/'analysis'/(label+'-windows.csv.gz'))
