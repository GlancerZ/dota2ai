"""Interpret real orders and attribute their first registered hit or earlier death."""
from score import *
from arena import BASE,HERE,readout
from roster import BOTS
import sys
def games(label):
    folder=BASE/label
    spec=json.loads((folder/'plan.json').read_bytes())
    for m in spec['cases']:
        f=folder/(m['match']+'.gz')
        if not f.exists():continue
        meta=json.loads(f.with_suffix('.json').read_bytes())
        assert meta['event_hash']==sha(f.read_bytes()) and not meta['failures']
        yield m,meta['rows'],read(f)
def records(m,pair,d):
    for p in (0,1):
        r=pair[p];team=p+2;start=teamclock(d,p)
        if m['sides'][p]['actor']!='hl3':continue
        issue={(round((float(x[1])-float(x[2])/1000)*7.5),int(x[3])):x for x in d[p,'A_GO'] if x[3] in ('5','6')}
        orders={round(float(x[0])*30):x for x in d[p,'OB_ORDER']}
        views={(int(x[0]),int(x[1])):list(map(float,x[2:])) for x in d[p,'CS_V']}
        locs=co.defaultdict(list)
        for a in d[p,'CS_F']:locs[int(a[1])].append((start+int(a[0])/7.5-float(a[2]),float(a[3])))
        deaths=co.defaultdict(list);hits=co.defaultdict(list)
        for k in (-1,0,1):
            for x in d[k,'OB_END']:deaths[int(x[1])].append((float(x[0]),k,int(x[4])))
        for x in d[p,'OB_DAMAGE']:
            if x[5]=='-1' and x[6]=='1':hits[int(x[1])].append((float(x[0]),int(x[3]),float(x[4])))
        for step,k,uid,hp,dist,*rest in d[p,'CS_Q']:
            if k not in ('5','6'):continue
            step,k,uid=map(int,[step,k,uid])
            u=dict(match=r['match'],p=p,policy=r['policy'],hero=r['hero'],opponent=r['opponent'],foe=r['foe'],
                step=step,kind=k,uid=uid,h=int(hp),distance=float(dist),result='idle')
            obs=views.get((step,uid))
            if obs:
                h,dmg,extra,eta,raw,slope,key,*_=obs
                u.update(dmg=dmg,extra=extra,eta=eta,raw=raw,slope=slope,key=int(key),
                    projected=(h-.74*raw-.26*eta*slope)/max(1,dmg))
            go=issue.get((step,k))
            if not go or go[4]!='1':
                u['result']='end' if not go else 'duplicate' if go[5]=='1' else 'veto'
                yield u;continue
            t=start+float(go[1])
            order=orders.get(round(30*t))
            if not order or (int(order[2])==team)!=(k==6):
                u['result']='unknown';yield u;continue
            n=int(order[1])
            u.update(t=round(t,5),entity=n,h_exec=int(order[3]),x=float(order[4]),y=float(order[5]))
            stop=min(r['duration']+start,t+1.85)
            death=min((x for x in deaths[n] if t-.003<=x[0]<=stop),default=None)
            if death:stop=death[0]+.003;u.update(dead=death[0],killer=death[1])
            hit=next((x for x in hits[n] if t-.003<=x[0]<=stop),None)
            attack=next((x for x in locs[uid] if t-.04<=x[0]<=stop+.04),None)
            if attack:u.update(launch=round(attack[0]-t,4),flight=attack[1])
            if hit and attack and abs(hit[0]-sum(attack))<.34:
                u.update(h_end=hit[1],amount=hit[2],impact=hit[0],real_eta=hit[0]-start-step/7.5)
                if obs:u.update(difference=round(hit[2]-dmg,2),eta_diff=round(u['real_eta']-eta,4),
                                hp_diff=round(hit[1]-u['projected']*dmg,2))
                if death and abs(death[0]-hit[0])<.003:
                    u['result']='success' if death[1:]==(p,-1) else 'tie'
                else:u['result']='early'
            elif hit:u['result']='unclear'
            elif death:
                u['result']='automatic' if death[1]==p else 'opponent' if death[1]==1-p else 'late'
            else:u['result']='no_contact'
            yield u
def analyze(label,save=True):
    actions=[y for trip in games(label) for y in records(*trip)]
    if save and actions:write_csv(BASE/label/'attacks.csv',actions)
    return actions
def view(label):
    a=analyze(label);raw=readout(label,False)
    for k in sorted(set(x['policy'] for x in a)):
        for name in ['all',*BOTS]:
            g=[x for x in a if x['policy']==k and (name=='all' or x['hero']==name) and x['kind']==5]
            if not g:continue
            players=[x for x in raw if x['policy']==k and (name=='all' or x['hero']==name)]
            m=compact(players)
            print(k,name,len(players),m['lh'],m['deny'],m['netxp'],len(g),
                  *[sum(x['result']==f for x in g) for f in ['success','early','late','opponent','veto']],
                  *[round(st.median([x[f] for x in g if f in x] or [0]),3) for f in ['difference','eta_diff','hp_diff']])
if __name__=='__main__':
    print('policy hero n lh dn net_xp q confirmed early late denied veto deltaDamage deltaETA deltaHP')
    for label in sys.argv[1:]:view(label)
