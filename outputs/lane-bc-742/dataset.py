from collections import defaultdict
import gzip,json,math
from pathlib import Path
import numpy as np
import torch
from features import encode,vector
from model import CLASSES,FEATURES
T=16;N=16
def load_single(file):
    file=Path(file)
    windows=[]
    name=file.name.split('.')[0]; pro=int(name.startswith('pro-'))
    rows=defaultdict(list)
    with gzip.open(file,'rt') as f:
        for r in map(json.loads,f): rows[r['player']].append(r)
    assert len(rows)==10
    for p,ep in rows.items():
        L=len(ep)
        assert all(0<r['maxhp'] and len(r['units'])<N and all(z[2]>0 for z in r['units']) for r in ep)
        pad=math.ceil(L/T)*T
        obs=np.zeros((pad,N,FEATURES),dtype=np.float32)
        # valid slot zero keeps all padding finite. Future counter labels are never read by the model.
        mask=np.zeros((pad,N),dtype=bool);mask[:,0]=1
        y=np.zeros((pad,19),dtype=np.float32)
        last_move=None
        for i,r in enumerate(ep):
            prev=ep[i-1] if i else None
            if prev: assert r['t']>prev['t'] and r['hits']>=prev['hits'] and r['hero']==prev['hero']
            if prev and r['t']-prev['t']>2:prev=None;last_move=None
            f=encode(r,prev,last_move);obs[i,:len(f)]=f;mask[i,:len(f)]=1
            s=1 if r['team']==2 else -1
            a=CLASSES.index(r['kind']) if r['kind'] in CLASSES else 3;n=len(r['units']);j=r['choice']
            assert 0<=j<=n and (a!=1 or j>0)
            prob=r.get('prob',-1.)
            # Bracket +1.5s. Censor if an increment cannot be placed on either side of the cutoff.
            label=-1
            for future in ep[i+1:i+100]:
                if future['t']>r['t']+1.5:
                    if future['hits']==r['hits']:label=0
                    break
                if future['hits']>r['hits']:
                    label=1
                    break
            u=r['units'];low=min(range(n),key=lambda k:u[k][1])+1 if n else 0
            eligible=[k for k in range(n) if u[k][5]<=r['range']+80]
            rule=(min(eligible,key=lambda k:u[k][1])+1 if eligible else min(range(n),key=lambda k:u[k][5])+1 if n else 0)
            motion=vector(*(s*d for d in r['move']))
            lastvec=vector(*(s*d for d in prev['move'])) if prev and prev['kind']=='move' else [0,0,0]
            if a==0:last_move=r
            y[i]=[int(r['kind']!='other'),pro,a,j,n,prob,*motion,label,int(r.get('ok',1)),low,rule,*lastvec,
                  int(prev is not None and prev['kind']=='move'),r['hits'],r['t']]
        windows.extend(zip(obs.reshape(-1,T,N,FEATURES),mask.reshape(-1,T,N),y.reshape(-1,T,y.shape[-1])))
    x,v,y=(torch.from_numpy(np.stack(group)) for group in zip(*windows))
    assert torch.isfinite(x).all() and torch.isfinite(y).all()
    n=int(v.sum(-1).max())
    return x[:,:,:n].clone(),v[:,:,:n].clone(),y
