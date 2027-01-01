"""Mid-wave accounting. Include creeps that die before the bot sees or attacks them."""
from score import *
from arena import HERE,BASE
from forensics import games,records
from roster import BOTS
import sys
def match_view(case,players,d):
    index=co.defaultdict(list)
    for s in d[-1,'OB_FRAME']:
        t,eid,team,h,x,y=map(int,s);index[t,team].append((eid,h,x,y))
    deaths=co.defaultdict(list)
    for k in (-1,0,1):
        for e in d[k,'OB_END']:
            t=float(e[0])
            if t<=case['duration']+.001 and abs(float(e[5])-float(e[6]))<=1650 and math.hypot(float(e[5]),float(e[6]))<6000:
                deaths[int(e[1]),int(e[2])].append((t,k,int(e[4]),int(float(e[5])),int(float(e[6]))))
    for events in deaths.values():events.sort()
    for p in (0,1):
        team=3-p
        pov=players[p]
        start=teamclock(d,p);base=round(start*30)
        visible=co.defaultdict(list)
        uidmap=co.defaultdict(co.Counter)
        if d[p,'V5_C']:
            for q in d[p,'V5_C']:
                step,uid,k,h,x0,y0=map(int,q[:6])
                if k!=5:continue
                candidates=set()
                for offset in (0,-1,1):
                    for n,h1,x,y in index[base+4*step+offset,team]:
                        if abs(h1-h)<=1 and (x-x0)**2+(y-y0)**2<=256:candidates.add(n)
                if len(candidates)==1:uidmap[uid][next(iter(candidates))]+=1
            for q in d[p,'V5_C']:
                step,uid,k,h=map(int,q[:4])
                if k!=5 or len(uidmap[uid])!=1:continue
                eid=next(iter(uidmap[uid]))
                visible[eid].append([start+step/7.5,h,float(q[17]),int(q[19]),float(q[18]),float(q[16]),float(q[21])])
        hurts=co.defaultdict(list)
        attempts=co.defaultdict(list)
        for q in d[p,'OB_ORDER']:
            if int(q[2])==team:attempts[int(q[1])].append(float(q[0]))
        for q in d[p,'OB_DAMAGE']:
            if int(q[2])==team:hurts[int(q[1])].append((float(q[0]),int(q[5])))
        status=d[p,'A_STATUS']
        loc=d[p,'CS_L']
        for (eid,tm),dead in deaths.items():
            if tm!=team:continue
            prior=-1
            for t,who,spell,x,y in dead:
                lower=max(prior+.002,t-14)
                prior=t
                obs=[v for v in visible[eid] if lower<=v[0]<=t+.002]
                order=[v for v in attempts[eid] if lower<=v<=t+.002]
                hit=[v for v,k in hurts[eid] if lower<=v<=t+.002 and k==-1]
                s=status[max(0,min(len(status)-1,round((t-start)*7.5)))]
                hp=float(s[3])/max(1,float(s[4]));alive=int(s[2])
                l=min(loc,key=lambda a:abs(int(a[0])/7.5+start-t)) if loc else None
                dist=round(math.hypot(x-float(l[5]),y-float(l[6]))) if l else -1
                if who==p:r='spell' if spell!=-1 else 'last_hit'
                elif who==1-p:r='denied'
                elif hit:r='early'
                elif order:r='ordered_late'
                elif not alive:r='dead'
                elif not obs:r='away' if dist>1300 else 'not_tracked'
                elif min(v[2] for v in obs)>128:r='distant'
                elif not any(v[3] for v in obs):r='busy'
                else:r='passed'
                yield dict(match=case['match'],p=p,hero=pov['hero'],policy=pov['policy'],foe=pov['foe'],opponent=pov['opponent'],
                    entity=eid,t=t,x=x,y=y,result=r,hp=round(hp,3),alive=alive,dist=dist,views=len(obs),
                    min_extra=round(min((v[2] for v in obs),default=-1)),
                    ready=sum(v[3] for v in obs),orders=len(order),landed=len(hit),first=int(t<30),tracked=int(bool(d[p,'V5_C'])))
def coverage(label,save=True):
    rows=[s for m in games(label) for s in match_view(*m)]
    if save and rows:write_csv(BASE/label/'waves.csv',rows)
    return rows
def report(rows):
    for k in sorted(set(r['policy'] for r in rows if r['tracked'])):
        for name in ('all',*BOTS):
            a=[r for r in rows if r['policy']==k and (r['hero']==name or name=='all')]
            n=len(set((r['match'],r['p']) for r in a))
            if not n:continue
            c=co.Counter(r['result'] for r in a)
            print(k,name,n,round(len(a)/n,1),' '.join('%s=%.2f'%(l,j/n) for l,j in c.most_common(12)))
if __name__=='__main__':
    for label in sys.argv[1:]:report(coverage(label))
