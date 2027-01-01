"""HL08. Post-game labels for the actual match duration. No server data as inputs."""
import numpy as np
from credit import WINDOWS
def power(q):
    return float(q[0])>=360-.01 and int(q[1])>=0 and int(q[1]) not in (5,7)
def curve(log,p,sec):
    # At a given game time, always sample the last state at or before it.
    d=lambda key:log[p,key]
    start=float(d('A_START')[0][0])
    v=np.asarray(d('A_STATUS'),float)
    k=np.clip(np.searchsorted(v[:,1]+start,sec+.0002,side='right')-1,0,len(v)-1)
    st=v[k]
    def count(events):
        return np.searchsorted(np.sort(events),sec+.0002,side='right')
    gold=st[:,9]-600
    for _,time0,ok,key,price,before,after in d('A_BUILD'):
        if int(ok) and int(price)>0 and int(before)-int(after)==int(price):
            gold+=int(price)*(sec+.0002>=float(time0)+start)
    # Exact level thresholds from HL05's audited counter. No predicted gold from orders.
    xp=np.cumsum([0,250,400,550,800,850,925,1050,1150,1250,1350,1450,1550])[st[:,7].astype(int).clip(0,12)]-st[:,8]
    # For levels above the calibrated HL05 table use live server XP samples (1 Hz).
    if np.max(st[:,7])>12:
        observed=np.asarray(d("OB_XP"),float)
        u=np.clip(np.searchsorted(observed[:,0],sec+.0002,side='right')-1,0,len(observed)-1)
        xp=np.where(st[:,7]>12,observed[u,2],xp)
    lh=count([float(e[0]) for e in d('OB_END') if int(e[2])!=2+p])
    dn=count([float(e[0]) for e in d('OB_END') if int(e[2])==2+p])
    deaths=st[:,14]
    hp=st[:,2]*st[:,3]/np.maximum(1,st[:,4])
    mp=st[:,5]/np.maximum(1,st[:,6])
    harm=np.zeros_like(sec)
    for t,_,amount,source,_ in d('OB_HURT'):
        if source=='1':harm+=float(amount)*(sec+.0002>=float(t))
    water=count([float(q[0]) for q in d('OB_GRAB') if q[1]=='7' or power(q)])
    # Only count time with a real, still-alive ward. Reward time is capped.
    sight=np.zeros_like(sec)
    for t,kind,uid,*xy in d('OB_PLANT'):
        t=float(t)
        dead=min([float(r[0]) for who in (-1,0,1) for r in log[who,'OB_REMOVE']
                  if r[2]==uid and r[1]==kind and float(r[0])>=t]+[t+25])
        sight+=np.clip(sec-t,0,dead-t)*(.017 if kind=='observer' else .006)
    removed=count([float(q[0]) for q in d('OB_REMOVE') if int(q[3])==1-p])
    return (.008*gold+.003*xp+.56*lh+.19*dn-2.0*deaths+.75*hp+.25*mp
            -.0015*harm+.9*water+sight+.22*removed)
def samples(case,log,meta):
    out=[]
    horizon=case["duration"]
    for p,row in enumerate(meta):
        choices=log[p,'V5_CHOICE']
        if not choices:continue
        a=np.array(choices,float)
        assert a.shape[1]==37 and np.all((a[:,4]<a[:,3])==a[:,2])
        now=a[:,0]/7.5+row['origin']
        head=a[:,1].astype(int)-1
        window=np.array(WINDOWS)[head]
        # Ignore the first 266ms, when the new decision cannot have taken effect yet.
        times=np.concatenate([now+8/30-.001,now+.50*window,now+window]).clip(0,horizon)
        returns=curve(log,p,times)-.75*curve(log,1-p,times)
        start,mid,final=np.split(returns,3)
        reward=.32*(mid-start)+.68*(final-start)
        for i,r in enumerate(choices):
            if now[i]+window[i]>horizon:continue
            out.append(dict(game=case['match'],seat=p,hero=row['hero'],time=now[i],head=head[i],
                action=a[i,2],prob=a[i,3],x=a[i,5:].tolist(),reward=reward[i]))
    return out
