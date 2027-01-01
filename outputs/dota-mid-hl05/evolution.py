"""Mirrored self-play on hand-designed evaluation terms, with hero shrinkage.
Each independent direction plays one cycle of 24 balanced games. In a quartet
both perturbations play both heroes on both sides. An action never uses these
post-game labels during play. Generation estimates are exploratory, not tests.
"""
from arena import *
import numpy as np
from score import write_csv
import math,statistics as st
LEARN=HERE/'search'
GROUPS=dict(archer=('windrunner','puck','nevermore'),melee=('void_spirit','ember_spirit','dragon_knight'))
# Five undirected cycles. Each pair of heroes meets exactly twice in each complete set.
CYCLES=((0,1,2,3,4,5),(0,1,2,3,5,4),(0,2,4,1,3,5),(0,2,5,1,4,3),(0,3,1,5,2,4))
def ring(a,b,base,rot):
    ids=CYCLES[rot%5]
    for j,(l,r) in enumerate(zip(ids,ids[1:]+ids[:1])):
        for u,v in [(l,r),(r,l)]:
            for m,n in [(a,b),(b,a)]:
                seed=base+4*j+2*(u==r)+(m==b)
                yield fixture(BOTS[u],BOTS[v],m,n,seed,j)
def grade(row):
    # Own CS and staying near lane get credit even against a bot with identical scores.
    return (row['lh']+.16*row['lh3']+.20*row['deny']-.21*row['opp_lh']
            +.0021*row['netxp']+.00145*row['netgold']-.022*row['low_pct']
            +.0014*row.get('margin_xp',row['netxp']*.5)+.0011*row.get('margin_gold',row['netgold']*.5)
            +.0015*row['xp']-2.1*row['deaths']+.45*row['kills'])
class Search:
    def __init__(self,tag,initial,bounds,base,spread=1,alpha=.42,pairs=6,shrink=(.58,.28,.14),k=0):
        assert re.fullmatch('[a-z0-9_]{1,24}',tag) and type(base) is int and 0<base<2e9
        assert len(shrink)==3 and abs(sum(shrink)-1)<1e-6 and 0<alpha<1
        self.weights=shrink;self.base=base;self.initial=initial;self.b=bounds
        self.alpha=alpha;self.pairs=pairs;self.names=sorted(bounds)
        self.mu0={h:[assign(initial,h).get(n,bounds[n][0]) for n in self.names] for h in BOTS}
        self.radius=np.array([bounds[n][1]*spread for n in self.names])
        self.lo=np.array([bounds[n][2] for n in self.names]);self.hi=np.array([bounds[n][3] for n in self.names])
        self.tag=tag;self.path=LEARN/tag;self.path.mkdir(parents=True,exist_ok=True)
        self.k=k
        setup=dict(method='paired shrinkage v1',initial=initial,bounds=bounds,base=base,alpha=alpha,pairs=pairs,shrink=shrink,spread=spread,source=sha(Path(__file__).read_bytes()),policy=sha(configuration(initial['source']).encode()))
        freeze(self.path/'search.json',dumps(setup))
        freeze(self.path/'evolution.py',Path(__file__).read_text())
    def config(self,vec):
        hp={}
        for j,h in enumerate(BOTS):
            hp[h]=dict(self.initial['heroes'].get(h,{}))
            for n,v in zip(self.names,np.clip(vec[j],self.lo,self.hi)):
                hp[h][n]=round(float(v),5)
        return scheme(self.initial['source'],dict(self.initial['config']),hp)
    def vector(self,p):
        return np.array([[assign(p,h)[n] for n in self.names] for h in BOTS],float)
    def center(self,i):
        if i==0:return np.array([self.mu0[h] for h in BOTS],float)
        return self.vector(json.loads((self.path/f'gen{i-1:02}.json').read_text())['candidate'])
    def plan(self,i):
        mu=self.center(i);rng=np.random.default_rng(self.base+i)
        assert np.all(self.lo<=mu) and np.all(mu<=self.hi)
        d=len(self.names)
        # Balanced signs in random orthogonal directions; cap each axis against outliers.
        vec=[]
        while len(vec)<self.pairs:
            q,_=np.linalg.qr(rng.standard_normal((d,d)))
            vec.extend(np.clip(q*math.sqrt(d),-1.65,1.65))
        vec=np.array(vec[:self.pairs]);players={};games=[]
        radii=np.maximum(.55,.90**i)*self.radius
        for j,v in enumerate(vec):
            names=[]
            for sign,key in [(1,'p'),(-1,'m')]:
                n=key+str(j);names.append(n)
                players[n]=self.config(mu+v[None,:]*sign*radii)
            for game in ring(*names,self.base+10000*i+100*j,rot=(j+2*i)%5):
                games.append(dict(game,block=game['block']+6*j))
        rng.shuffle(games)
        return players,games,vec,radii
    def changes(self,data,players,i,vec,radii,label):
        # For each hero, compare scores of both signs on mirrored seat and matchup.
        a=co.defaultdict(list)
        for r in data:
            j=int(r['policy'][1:])
            a[j,r['policy'][0],r['hero']].append(r)
        dif=[];signals=[];directions=[]
        for j in range(self.pairs):
            delta=[]
            for h in BOTS:
                p=a[j,'p',h];m=a[j,'m',h]
                check=lambda v:sorted((u['side'],u['opponent']) for u in v)
                assert len(p)==len(m)==4 and check(p)==check(m)
                up,down=map(lambda ss:np.mean(list(map(grade,ss))), (p,m))
                lh=np.mean([r['lh'] for r in p])-np.mean([r['lh'] for r in m])
                delta.append(float(up-down))
                dif.append(dict(pair=j,hero=h,reward_plus=round(float(up),4),reward_minus=round(float(down),4),diff=round(float(up-down),4),lh=round(float(lh),4)))
            signals.append(delta)
            directions.append((self.vector(players['p'+str(j)])-self.vector(players['m'+str(j)]))/(2*radii))
        y=np.clip(signals,-16,16);x=np.array(directions)
        shared=y.mean(1,keepdims=True)
        reward=np.zeros_like(y)
        for l,h in enumerate(BOTS):
            group=next(g for g in GROUPS.values() if h in g)
            local=y[:,[BOTS.index(hh) for hh in group]].mean(1)
            reward[:,l]=self.weights[0]*shared[:,0]+self.weights[1]*local+self.weights[2]*y[:,l]
        # Normalize by direction-to-direction variance with a floor, then ridge shrink.
        reward=reward/np.maximum(2.5,np.sqrt((reward*reward).mean(0,keepdims=True)))
        steps=[]
        for j,h in enumerate(BOTS):
            z=x[:,j,:];g=z.T@np.linalg.solve(z@z.T+np.eye(self.pairs)*(max(2.,len(self.names)*.35)),reward[:,j])
            step=np.clip(g/max(.12,np.sqrt((g*g).mean())),-1.55,1.55)
            steps.append(step*radii*self.alpha)
        proposal=self.config(self.center(i)+np.array(steps))
        doc=dict(generation=i,label=label,examples=len(data),matches=len(data)//2,noise=vec.round(5).tolist(),
            scale=radii.tolist(),keys=self.names,signals=signals,summary=compact(data),candidate=proposal)
        freeze(self.path/f'gen{i:02}.json',dumps(doc))
        write_csv(self.path/f'deltas{i:02}.csv',dif)
        return proposal
    def fit(self,n,slots=8):
        for i in range(self.k,n):
            players,games,vec,radii=self.plan(i);label=f'{self.tag}_g{i:02}'
            rows=run(label,games,players,slots=slots)
            proposal=self.changes(rows,players,i,vec,radii,label)
            print('Updated',label,compact(rows),flush=True)
        return self.config(self.center(n))
def validate():
    import tempfile
    global LEARN
    with tempfile.TemporaryDirectory() as p:
        LEARN=Path(p)
        s=Search('synthetic',scheme('v2',dict(axe=1)),dict(early=(.35,.1,.1,.75),earlyDn=(.34,.15,.15,.80)),82862,pairs=5)
        for i in range(3):
            a,g,v,r=s.plan(i);data=[]
            for event in g:
                for j,side in enumerate(event['sides']):
                    h=side['hero'];u=assign(a[side['policy']],h)
                    lh=20+15*u['early']-12*u['earlyDn']+BOTS.index(h)
                    data.append(dict(side,side=j,opponent=event['sides'][1-j]['hero'],lh=lh,opp_lh=15,lh3=10,xp=2200,deny=4,deaths=0,netxp=0,netgold=0,
                        low_pct=5,kills=0))
            proposal=s.changes(data,a,i,v,r,'synthetic')
        assert all(assign(proposal,h)['early']>.35 and assign(proposal,h)['earlyDn']<.34 for h in BOTS)
        print('Synthetic direction and balance checks passed')
if __name__=='__main__':validate()
