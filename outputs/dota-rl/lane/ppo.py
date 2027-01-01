"""Shared binary policy for attack timing. Only standard NumPy is required."""
import json
from pathlib import Path
import numpy as np

FEATURES = ['bias','hp_hits','one_hit','near_hit','forecast','loss_rate','ranged','travel','support']
D = len(FEATURES)


def initial():
    # A weak, stochastic policy. No last-hit timing heuristic in the initial weights.
    return {'format':1, 'features':FEATURES, 'updates':0,
            'actor':[-0.9]+[0.]*(D-1), 'critic':[0.]*D}


def check(model):
    if model['format']!=1 or model['features']!=FEATURES or type(model['updates'])!=int:
        raise ValueError('Unsupported checkpoint')
    for k in ('actor','critic'):
        w=np.asarray(model[k],dtype=float)
        if w.shape!=(D,) or not np.isfinite(w).all() or np.max(np.abs(w))>100:
            raise ValueError('Invalid '+k+' weights')
    return model


def sigmoid(z):
    return 1/(1+np.exp(-np.clip(z,-12.,12.)))


def check_batch(data):
    if data.ndim!=2 or data.shape[1]!=6+D or len(data)==0 or not np.isfinite(data).all():
        raise ValueError('Invalid data matrix')
    # [episode, time, elapsed to next decision, observed reward, action, behaviour p, x...]
    if not (np.all(data[:,2]>0) and np.all(data[:,3]>=0)
            and np.all(np.isin(data[:,4],[0,1])) and np.all((data[:,5]>0)&(data[:,5]<1))):
        raise ValueError('Invalid transition')
    if np.any(np.diff(data[:,0])<0):
        raise ValueError('Grouped episodes required')


def gae(data, critic, gamma=.94, lam=.88):
    """Finite-horizon returns. Wall clock and other heroes must never carry across boundaries."""
    value=data[:,6:]@critic
    adv=np.zeros(len(value))
    for i in range(len(value)-1,-1,-1):
        done=i+1==len(value) or data[i+1,0]!=data[i,0]
        discount=gamma**data[i,2]
        adv[i]=data[i,3]-value[i]
        if not done:
            adv[i]+=discount*(value[i+1]+lam*adv[i+1])
    return adv,adv+value


def kl(old,p):
    return float(np.mean(old*np.log(old/p)+(1-old)*np.log((1-old)/(1-p))))


def labels(x):
    hit=(x[:,2]>0) | ((x[:,3]>0) & (x[:,4]<-.45))
    return hit, (x[:,1]>.55) | hit


def balanced_weights(x):
    # Reweight the auxiliary loss only. Reweighting PPO advantages would bias
    # the on-policy gradient. Count once for the whole batch, not per minibatch.
    hit,known=labels(x)
    count=int(known.sum())
    if not count or not hit.any() or not (known & ~hit).any():
        return np.ones(len(x))
    return np.where(hit,min(5.,count/(2*hit.sum())),
                    min(5.,count/(2*(known & ~hit).sum())))


def gradient(x, a, old, advantage, actor, guidance):
    z=x@actor
    p=sigmoid(z)
    ratio=np.where(a>0,p/old,(1-p)/(1-old))
    blocked=((advantage>0)&(ratio>1.20)) | ((advantage<0)&(ratio<.80))
    score=np.where(blocked,0.,advantage*ratio*(a-p))
    score-=.01*z*p*(1-p)
    # A sparse, auxiliary imitation loss. Uncertain timing is deliberately not labelled.
    # Only use measurements available before this action.
    label,confident=labels(x)
    score+=guidance*confident*(label-p)
    score[np.abs(z)>=12]=0.
    return x.T@score/len(x)


def update(model, data, enhanced=True, seed=1, balance=False):
    check(model)
    check_batch(data)
    x=data[:,6:]
    actor=np.array(model['actor'],float)
    critic=np.array(model['critic'],float)
    a, old=data[:,4],data[:,5]
    if np.max(np.abs(sigmoid(x@actor)-old))>3e-4:
        raise ValueError('Behaviour probability mismatch. Stale or mixed rollout.')
    adv,ret=gae(data,critic)
    adv=(adv-adv.mean())/max(adv.std(),1e-8)
    rng=np.random.default_rng(seed)
    epochs=4 if enhanced else 1
    weights=balanced_weights(x) if enhanced and balance else np.ones(len(x))
    batches=max(1,(len(data)+127)//128)
    used=0
    stopped=False
    for _ in range(epochs):
        for ix in np.array_split(rng.permutation(len(x)),batches):
            g=gradient(x[ix],a[ix],old[ix],adv[ix],actor,.8*weights[ix] if enhanced else 0.)
            proposal=actor+(.95/batches)*g/max(1.,float(np.linalg.norm(g)))
            if kl(old,sigmoid(x@proposal))>.055:
                stopped=True
                break
            actor=proposal
            residual=np.clip(ret[ix]-x[ix]@critic,-1,1)
            critic+=(.16/batches)*(x[ix].T@residual)/len(ix)
            used+=len(ix)
        if stopped: break
    out=dict(model,actor=actor.tolist(),critic=critic.tolist(),updates=model['updates']+1)
    metrics=dict(samples=len(x),used=used,passes=used/len(x),early_stop=stopped,
                 mean_kl=kl(old,sigmoid(x@actor)),mean_reward=float(data[:,3].mean()))
    return check(out),metrics


def save_json(path, data):
    path=Path(path)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,allow_nan=False,indent=2)+'\n')
    tmp.replace(path)
