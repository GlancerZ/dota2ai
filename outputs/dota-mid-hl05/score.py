"""Turn isolated server events into side-specific records. Never imported from Lua."""
import csv, json,gzip,statistics as st,collections as co,math,hashlib,io
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def write_csv(path,data):
    keys=list(dict.fromkeys(k for x in data for k in x))
    with Path(path).open('w',newline='') as f:
        w=csv.DictWriter(f,keys);w.writeheader();w.writerows(data)
def events(stream):
    d=co.defaultdict(list)
    for line in stream.decode().splitlines():
        if not line:continue
        key,p,*a=line.split()
        d[int(p),key].append(a)
    return d
def read(path):return events(gzip.decompress(Path(path).read_bytes()))
def teamclock(d,p):
    return float((d[p,'CS_START'] or d[p,'A_START'])[0][0])
def score(d,case):
    sides=[];reasons=[]
    limit=case['duration']
    for p in (0,1):
        side=case['sides'][p]
        hero,policy=side['hero'],side['policy']
        t0=teamclock(d,p)
        team,name,role,_,ai=d[p,'A_HERO'][0]
        assert int(team)==2+p and name==hero and role=='2' and ai==side['actor'],(team,name,side)
        assert len(d[p,'LANE_END'])==1
        team,unit,sec,lh=d[p,'LANE_END'][0]
        assert unit==hero and int(team)==2+p and limit-.025<=float(sec)<=limit+.17
        end=float(d[p,'A_START'][0][0])+float(sec);lh=int(lh)
        s=[list(map(float,a)) for a in d[p,'A_STATUS']]
        if len(s)<limit*7.5-3 or s[0][1]>.18 or s[-1][1]<limit-.20 or any(b[1]-a[1]>.28 for a,b in zip(s,s[1:])):
            reasons.append('cadence'+str(p))
        def at(t):
            j=min(len(s)-1,round(t*7.5))
            if abs(s[j][1]-t)<.01:return s[j]
            return min(s,key=lambda a:abs(t-a[1]))
        live=[x for x in d[p,'A_GO'] if int(x[4])]
        lag=min(float(x[2]) for x in live) if live else 999999.
        assert lag>=266.50,(lag,p)
        # Both deny orders and last hits are directed at lane creeps. Never infer
        # a miss if the game engine is delaying all instructions from this side.
        issued=[round(30*(float(x[1])+t0)) for x in live if x[3] in ('5','6')]
        orders={round(30*float(x[0])) for x in d[p,'OB_ORDER']}
        synced=sum(t in orders for t in issued)
        if len(issued)>=3 and synced<(.90 if ai=='hl3' else .30)*len(issued):reasons.append('commands'+str(p))
        if ai=='hl3' and t0>.101:reasons.append('origin'+str(p))
        kills=[x for x in d[p,'OB_END'] if float(x[0])<=end+.001]
        cs=[x for x in kills if int(x[2])!=2+p]
        deny=sum(int(x[2])==2+p for x in kills)
        if abs(lh-len(cs))>1:reasons.append('unmatched'+str(p))
        basic=sum(x[4]=='-1' for x in cs)
        before0=next((int(x[5]) for x in d[p,'A_BUILD']),-1)
        # Rare races allow default shop code to buy a 500-gold item before first Think().
        # Reject both sides if the scripted controller did not start from exactly 600.
        if int(s[0][9])!=600 or before0!=600:reasons.append('starting_gold'+str(p))
        spent=0;items=[]
        for _,t,ok,key,price,before,after in d[p,'A_BUILD']:
            if float(t)>limit+.001:continue
            if int(ok) and int(price)>0 and before!=after:
                assert int(before)-int(after)==int(price),(before,after,price,key)
                spent+=int(price);items.append(key[5:])
        fin=s[-1];hp=[r[3]/max(1,r[4]) for r in s];gold=int(fin[9]-s[0][9])+spent
        xpByT={int(x[1]):int(x[2]) for x in d[p,'OB_XP']}
        costs=[250,400,550,800,850,925,1050,1150,1250,1350,1450,1550]
        def xp(r):return int(sum(costs[:int(r[7])])-r[8])
        totalxp=xpByT.get(limit,xp(fin))-xpByT.get(0,xp(s[0]))
        lane=d[p,'CS_L']
        score=dict(match=case['match'],seed=case['seed'],seat=p,side=('rad','dire')[p],hero=hero,policy=policy,
            opponent=case['sides'][1-p]['hero'],foe=case['sides'][1-p]['policy'],duration=limit,block=case['block'],
            lh=lh,deny=int(fin[12]) if deny<int(fin[12]) or deny>int(fin[12])+1 else deny,gold=gold,xp=totalxp,
            hp_end=int(fin[3]),kills=int(fin[13]),deaths=int(fin[14]),
            low_pct=round(100*sum(x<.24 for x in hp)/len(hp),2),health=round(100*st.mean(hp),2),
            n_actions=len(live),spells=sum(x[3]=='9' for x in live),cs_spells=lh-basic,obs_lh=len(cs),
            targets=sum(x[3]=='5' for x in live),denies=sum(x[3]=='6' for x in live),trades=sum(x[3]=='7' for x in live),
            lane_sec=round(sum(int(x[2])>0 for x in lane)*32/30,2),build='|'.join(items),
            initial_gold=int(s[0][9]),first_order_gold=before0,steps=len(s),min_delay=round(lag,4),issued=len(issued),synced=synced,origin=t0,
            xp_error=totalxp-(xp(fin)-xp(s[0])),net=int(fin[10]))
        # Time-averaged earned cash and XP across four-tick observations.
        # Income retained through a purchase stays in the economic score.
        # For the exact landmarks, prefer the server's independent XP count.
        paid=[(float(x[1]),int(x[4])) for x in d[p,'A_BUILD']
              if int(x[2]) and int(x[4])>0 and int(x[5])-int(x[6])==int(x[4])]
        cash=0;last=0;cum_cash=0;cum_xp=0
        for snap in s:
            while last<len(paid) and paid[last][0]<=snap[1]+.0002:
                cash+=paid[last][1];last+=1
            cum_cash+=int(snap[9]-s[0][9])+cash
            cum_xp+=xp(snap)-xp(s[0])
        score['avg_gold']=round(cum_cash/len(s),4)
        score['avg_xp']=round(cum_xp/len(s),4)
        for t in range(30,limit+1,30):
            a=at(t);j=str(t)
            score['cash_t'+j]=int(a[9]-s[0][9])+sum(b for u,b in paid if u<=a[1]+.0002)
            score['xp_t'+j]=xpByT.get(t,xp(a))-xpByT.get(0,xp(s[0]))
        for t in range(60,limit+1,60):
            a=at(t);minute=str(t//60)
            score['lh'+minute]=int(a[11]) if t<limit else lh
            score['dn'+minute]=int(a[12])
            score['xp'+minute]=xpByT.get(t,xp(a))
        for kind in [1,2,3]:
            score['hurt'+str(kind)]=round(sum(float(x[2]) for x in d[p,'OB_HURT'] if int(x[3])==kind and float(x[0])<=end+.001))
        sides.append(score)
    for p,x in enumerate(sides):
        other=sides[1-p]
        for k in ['lh','deny','gold','xp','deaths','kills']:x['opp_'+k]=other[k]
        x['netxp']=x['xp']-other['xp'];x['netgold']=x['gold']-other['gold']
        x['lead']=x['lh']-other['lh']
        x['margin_gold']=round(x['avg_gold']-other['avg_gold'],4)
        x['margin_xp']=round(x['avg_xp']-other['avg_xp'],4)
        # Search value in approximate creep equivalents. Raw measurements decide publication.
        x['value']=round(x['lh']+.28*x['deny']-.43*other['lh']+.0035*x['netxp']+.003*x['netgold']-2.4*x['deaths']+.45*x['kills']-.027*x['low_pct'],4)
    return sides,reasons
def compact(rows):
    fields=['lh','deny','opp_lh','netgold','netxp','deaths','kills','low_pct','lh3','value']
    return {k:round(st.mean(r[k] for r in rows),3) for k in fields if rows and k in rows[0]}
