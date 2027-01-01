import math
from model import CLASSES
def vector(x,y):
    length=math.hypot(x,y);return [x/max(1,length),y/max(1,length),math.log1p(length)/9]
def encode(r,prev,last_move=None):
    # No current command, target, teacher probability, command outcome or future counter in inputs.
    x,y=r['xy'];s=1 if r['team']==2 else -1
    rng=r['range']; dmg=max(1,r['damage'])
    dt=r['t']-prev['t'] if prev else 0
    velocity=[s*(a-b)/max(10,dt*400) for a,b in zip(r['xy'],prev['xy'])] if prev else [0.,0.]
    front=r.get('front',[0,0]);pro=int('prob' not in r)
    hero=[1,pro,rng/800,dmg/100,r['hp']/max(1,r['maxhp']),s*x/8000,s*y/8000,
        *[max(-1,min(1,v)) for v in velocity],*vector(s*front[0],s*front[1]),
        min(dt,2)/2,len(r['units'])/10,*[int(bool(prev and prev['kind']==a)) for a in CLASSES],
        *([s*prev['move'][j]/max(1,math.hypot(*prev['move'])) for j in range(2)] if prev else [0,0]),r['t']/180]
    # Past self-issued actions may be used. Enemy positions and all world features remain delayed.
    if last_move and 0 < r['t']-last_move['t']<2:
        dx,dy=[s*(a+b-c) for a,b,c in zip(last_move['xy'],last_move['move'],r['xy'])]
        hero.extend([*vector(dx,dy),min(1,(r['t']-last_move['t'])/2),1.])
    else:hero.extend([0.,0.,0.,1.,0.])
    out=[hero]
    hist={c[0]:c[1] for c in prev['units']} if prev else {}
    for uid,h,m,dx,dy,d,actual in r['units']:
        ratio=h/(actual or dmg)
        out.append([0,pro,h/600,h/max(1,m),m/600,s*dx/1300,s*dy/1300,d/1300,
                    *vector(s*dx,s*dy),(d-rng)/1300,int(d<=rng+80),int(d<=rng),min(4,ratio)/4,
                    int(ratio<=1),int(ratio<=1.6),min(2,max(0,hist.get(uid,h)-h)/dmg/max(.02,dt))/2,
                    int(uid in hist),rng/800]+[0]*6)
    return out
