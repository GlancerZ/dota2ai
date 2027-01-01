"""Learn short-horizon lane outcomes from real, completed matches. No online access to labels."""
from arena6 import *
import numpy as np
import torch
from torch import nn
from torch.nn import functional as TF
torch.set_num_threads(3)
torch.manual_seed(6117)
D=16
inputs=22
hist=4
class Temporal(nn.Module):
    """One causal attention block. Only the final query is needed for deployment."""
    def __init__(self):
        super().__init__()
        self.embed=nn.Linear(inputs,D)
        self.pos=nn.Parameter(torch.randn(hist,D)*.03)
        self.query=nn.Linear(D,D);self.key=nn.Linear(D,D);self.value=nn.Linear(D,D)
        self.out=nn.Linear(D,D)
        self.ff=nn.Linear(D,32)
        self.back=nn.Linear(32,D)
        self.head=nn.Linear(D,4)
    def forward(self,x):
        e=torch.tanh(self.embed(x)+self.pos)
        q=self.query(e[:,-1:,:])
        p=torch.softmax(q@self.key(e).transpose(1,2)/4,-1)
        z=e[:,-1]+self.out((p@self.value(e)).squeeze(1))
        return self.head(z+self.back(torch.tanh(self.ff(z))))
def samples(f):
    meta=json.loads(f.with_suffix('.json').read_text())
    assert sha(f.read_bytes())==meta['event_hash'] and not meta['failures']
    data=score.read(f)
    for row in meta['rows']:
        p=row['seat']
        h=BOTS.index(row['hero'])
        zones={int(a[0]):list(map(float,a[1:])) for a in data[p,'V5_ZONE']}
        hist4=[]
        v=[None,None]
        for seat in (0,1):
            v[seat]=np.asarray(data[seat,'A_STATUS'],dtype=float)
        if not all(len(s)==2250 and np.array_equal(s[:,0],np.arange(len(s))) for s in v):continue
        hit=np.zeros(2251)
        for rec in data[1-p,'OB_HURT']:
            if rec[3]=='1':
                hit[min(2250,max(0,round(float(rec[0])*7.5)))]+=float(rec[2])
        hit=hit.cumsum()
        own=v[p];foe=v[1-p]
        last=-100
        for a in data[p,'CS_L']:
            i=int(a[0])
            if i not in zones or i+60>=len(own):continue
            hp,ne,no,fd,x,y,bad=map(float,a[1:])
            z=zones[i]
            if len(z)!=8:continue
            values=[hp,min(ne,8)/6,min(no,8)/6,min(fd,1450)/1450,
              max(-1,min(1,(x+y)*(1-2*p)/3200)),min(1,abs(x-y)/1800),bad,
              min(4,z[0])/3,min(6,z[1])/5,min(6,z[2])/5,*z[3:],min(i/2250,1)]+[float(h==j) for j in range(6)]
            if i-last>24:hist4=[]
            last=i
            hist4=(hist4+[values])[-4:]
            if i<160 or abs(x)+abs(y)>4900 or own[i,2]!=1:continue
            window=own[i+1:i+61]
            labels=[float(own[i,3]-window[:,3].min()>=.12*own[i,4] or window[:,2].min()<1),
                float((own[i+60,11:13]-own[i,11:13]).sum()>=1),
                float(hit[i+60]-hit[i]>=45),float(foe[i+60,11]>foe[i,11])]
            yield [hist4[0]]*(4-len(hist4))+hist4,labels
def dataset():
    files=sorted((OLD/'results'/'duel75').glob('duel75-*.gz'))+sorted((OLD/'results'/'rematch87').glob('rematch87-*.gz'))
    # Hold out entire ordered matchups in BOTH directions. Never split a game by frame.
    splits={'learn':[],'test':[]}
    src=[]
    for i,f in enumerate(files):
        if i%120==0:print('reading',i,len(files),flush=True)
        m=json.loads(f.with_suffix('.json').read_text())
        pair=sorted(BOTS.index(r['hero']) for r in m['rows'])
        key='test' if pair in ([0,3],[1,5],[2,4]) else 'learn'
        a=list(samples(f))
        if a:
            splits[key].append((np.asarray([x for x,y in a],np.float32),np.asarray([y for x,y in a],np.float32)))
            src.append((f.stem,m['event_hash'],len(a),key))
    TEMP.mkdir(exist_ok=True,parents=True)
    data={}
    for k,v in splits.items():data[k+'X'],data[k+'Y']=[np.concatenate(a) for a in zip(*v)]
    np.savez(TEMP/'lane.npz',**data)
    (HERE/'inputs.json').write_text(dumps(src))
def train():
    dat=np.load(TEMP/'lane.npz')
    x,y,v,w=[torch.tensor(dat[k]) for k in ['learnX','learnY','testX','testY']]
    print('samples',x.shape,v.shape,'test base',w.mean(0))
    model=Temporal()
    opt=torch.optim.AdamW(model.parameters(),lr=.003)
    for epoch in range(13):
        for ix in torch.randperm(len(x)).split(1024):
            z=model(x[ix]);loss=TF.binary_cross_entropy_with_logits(z,y[ix])
            opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        with torch.no_grad():
            if epoch%4==0:print(epoch,TF.binary_cross_entropy_with_logits(model(v),w).item())
    model.eval()
    with torch.no_grad():
        prob=torch.sigmoid(model(v))
        brier=lambda output: ((output-w)**2).mean(0).tolist()
        stats=dict(learn=len(x),test=len(v),params=sum(t.numel() for t in model.parameters()),
            targets=['hp_loss','own_cs','hero_damage','opponent_lh'],brier=brier(prob),
            constant_brier=brier(y.mean(0)),rates=w.mean(0).tolist(),epochs=13)
        print(stats)
        weights={k.replace('.','_'):t.tolist() for k,t in model.state_dict().items()}
        (HERE/'temporal.json').write_text(json.dumps(weights))
        (HERE/'metrics.json').write_text(dumps(stats))
        np.savez(TEMP/'parity.npz',x=v[::431],p=prob[::431])
if __name__=='__main__':
    if 'reuse' not in sys.argv:dataset()
    train()
