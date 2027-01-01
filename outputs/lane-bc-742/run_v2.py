"""Continue the compact v1 policy with professional data only."""
import copy,hashlib,json,os,time,math,argparse
from pathlib import Path
import torch
from torch.nn import functional as F
from dataset import T,N,FEATURES
from model import Policy,CLASSES

def load(mid):
    f=Path('cache',mid+'.pt')
    if not f.exists():
        from prepare import prepare
        if not prepare(mid):raise FileNotFoundError(mid)
    rec=torch.load(f,map_location='cpu',weights_only=True,mmap=True)
    assert rec['hash']==hashlib.sha256(Path('data/pro-'+mid+'.jsonl.gz').read_bytes()).hexdigest()
    return rec['x'],rec['valid'],rec['y']
def ids(fold):
    return sorted(mid for mid,which in json.load(open('splits.json')).items() if which==fold)

def games(fold):
    # Materialize once. Use views into mmap-backed files when grouping similar entity counts.
    raw=[load(k) for k in ids(fold)]
    sizes=[d[0].shape[0] for d in raw]
    total=sum(sizes);maxn=max(d[0].shape[2] for d in raw)
    x=torch.zeros(total,T,maxn,FEATURES)
    v=torch.zeros(total,T,maxn,dtype=torch.bool)
    y=torch.empty(total,T,raw[0][2].shape[-1])
    p=0
    for (a,b,c),size in zip(raw,sizes):
        n=a.shape[2];x[p:p+size,:,:n]=a;v[p:p+size,:,:n]=b;y[p:p+size]=c
        p+=size
    return x,v,y

def model_from(file):
    m=Policy();c=torch.load(file,weights_only=True,map_location='cpu')
    assert tuple(c['classes'])==tuple(CLASSES) and c['window']==T
    m.load_state_dict(c['state'])
    return m

def batch_loss(output,y):
    act,tgt,_,mov,hit=output
    keep=y[...,0].bool()
    act,tgt,mov,hit,y=[a[keep] for a in (act,tgt,mov,hit,y)]
    a=y[:,2].long()
    # Emphasize the less frequent creep attacks during training. Remove the relative class weight at inference.
    w=torch.tensor([1.,2.,1.5,1.])
    action=F.cross_entropy(act+w.log(),a,weight=w)
    def avg(vals,mask):return (vals*mask).sum()/mask.sum().clamp_min(1)
    target=avg(F.cross_entropy(tgt,y[:,3].long(),reduction='none'),(a==1)&(y[:,4]>1))
    direction=avg(1-F.cosine_similarity(mov[:,:2],y[:,6:8],eps=1e-5),a==0)
    length=avg((mov[:,2]-y[:,8]).square(),a==0)
    kill=avg(F.binary_cross_entropy_with_logits(hit,y[:,9].clamp_min(0),reduction='none',pos_weight=hit.new_tensor(5.)),y[:,9]>=0)
    return action+.40*target+.35*direction+1.25*length+.12*kill

@torch.inference_mode()
def scores(m,d):
    m.eval()
    x,v,y=d
    res=[[] for _ in range(5)]
    for i in range(0,len(x),72):
        out=m(x[i:i+72],v[i:i+72])
        for j,z in enumerate(out):res[j].append(z)
    mask=y[...,0].bool()
    return tuple(torch.cat(k)[mask] for k in res)+(y[mask],)

def ap(prob,true):
    selected=true.float()[prob.argsort(descending=True)]
    return float(((selected.cumsum(0)/torch.arange(1,len(selected)+1))*selected).sum()/selected.sum().clamp_min(1))

def evidence(s):
    logits,target,_,move,hit,y=s
    label=y[:,2].long();attack=label==1;multi=attack&(y[:,4]>1)
    valid_hit=y[:,9]>=0
    angle=torch.rad2deg(torch.acos(F.cosine_similarity(move[:,:2],y[:,6:8]).clamp(-1,1)))[label==0]
    return dict(n=len(y),nll=float(F.cross_entropy(logits,label)),attack_AP=ap(logits.softmax(-1)[:,1],attack),
        multi_count=int(multi.sum()),target_multi=float((target.argmax(-1)[multi]==y[multi,3]).float().mean()),
        script_multi=float((y[multi,12]==y[multi,3]).float().mean()),
        move_median_deg=float(angle.median()),within45=float((angle<=45).float().mean()),
        hit_window_AP=ap(hit[valid_hit],y[valid_hit,9]))
def criterion(v):
    return v['nll']+.30*(1-v['target_multi'])+.25*(1-v['within45'])-.2*v['attack_AP']

def main():
    args=argparse.ArgumentParser()
    args.add_argument('--epochs',type=int,default=5);args.add_argument('--threads',type=int,default=2)
    args.add_argument('--from-scratch', action='store_true', help='Start without a previous checkpoint')
    args.add_argument('--out',default='trained');opt=args.parse_args()
    out=Path(opt.out);out.mkdir(exist_ok=True)
    torch.set_num_threads(opt.threads);torch.manual_seed(49011)
    val=games('validation')
    m=Policy() if opt.from_scratch else model_from('initial/lane-mamba.pt')
    start=evidence(scores(m,val));print('Initial validation',start,flush=True)
    x,v,y=games('train');samples=int(y[...,0].sum())
    assert (y[:,:,1][y[...,0]==1]==1).all()
    print(len(x),'sequences,',samples,'supervised windows',x.shape,flush=True)
    size=v.sum(-1).amax(-1);ok=y[...,0].bool().any(-1)
    groups=[(ok&(size>a)&(size<=b)).nonzero().flatten() for a,b in [(0,1),(1,4),(4,6),(6,9),(9,N)]]
    optm=torch.optim.AdamW(m.parameters(),lr=.00075,weight_decay=.008)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(optm,opt.epochs,eta_min=.00009)
    history=[];best=1e9
    for ep in range(1,opt.epochs+1):
        m.train();tot=0;ts=time.monotonic()
        batches=[batch for g in groups for batch in g[torch.randperm(len(g))].split(96) if len(batch)]
        for step,k in enumerate(torch.randperm(len(batches)).tolist()):
            ix=batches[k];n=int(size[ix].max())
            loss=batch_loss(m(x[:,:,:n][ix],v[:,:,:n][ix]),y[ix])
            optm.zero_grad(set_to_none=True);loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
            optm.step();tot+=float(loss.detach())
            if step%250==249:print(ep,step+1,'/',len(batches),round(time.monotonic()-ts,2),'s',flush=True)
        schedule.step()
        valid=evidence(scores(m,val));mark=criterion(valid)
        history.append(dict(epoch=ep,loss=tot/len(batches),validation=valid,criterion=mark,seconds=time.monotonic()-ts))
        print('epoch',ep,history[-1],flush=True)
        if mark<best:
            best=mark;best_epoch=ep
            torch.save(dict(state=m.state_dict(),parameters=sum(p.numel() for p in m.parameters()),window=T,classes=CLASSES,seed=49011,epochs=ep),
                       out/'lane-mamba.pt')
        (out/'training.json').write_text(json.dumps(dict(best_epoch=best_epoch,samples=samples,seed=49011,initial_validation=start,history=history),indent=2))
if __name__=='__main__':main()
