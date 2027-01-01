"""Stream a single complete pass of every recovered game, from the previous imitation policy."""
from pathlib import Path
from run_v2 import load,model_from,batch_loss,T,FEATURES,N,CLASSES
import json,random,torch,sys,time,os,traceback
from collections import Counter

def train_block(m,optim,ids):
    raw=[load(mid) for mid in ids]
    n=sum(len(a) for a,b,c in raw)
    x=torch.zeros(n,T,max(d[0].shape[2] for d in raw),FEATURES)
    v=torch.zeros(x.shape[:3],dtype=torch.bool);y=torch.cat([t[2] for t in raw])
    k=0;num={}
    for mid,(a,b,c) in zip(ids,raw):
        x[k:k+len(a),:,:a.size(2)]=a;v[k:k+len(a),:,:a.size(2)]=b;k+=len(a)
        mask=c[...,0]==1
        num[mid]=dict(zip(CLASSES,torch.bincount(c[mask][:,2].long(),minlength=4).tolist()))
    sizes=v.sum(-1).amax(-1);valid=y[...,0].bool().any(-1)
    batches=[]
    for lo,hi in [(0,1),(1,4),(4,6),(6,9),(9,N)]:
        g=(valid&(sizes>lo)&(sizes<=hi)).nonzero().flatten()
        if len(g):batches.extend(g[torch.randperm(len(g))].split(96))
    total=0
    for i in torch.randperm(len(batches)).tolist():
        z=batches[i];top=int(sizes[z].max())
        loss=batch_loss(m(x[:,:,:top][z],v[:,:,:top][z]),y[z])
        optim.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
        optim.step();total+=loss.item()
    return dict(ids=ids,counts=num,loss=total/len(batches),steps=len(batches))

def main():
    torch.set_num_threads(2);torch.manual_seed(7421)
    m=model_from('initial/lane-mamba.pt');m.train()
    optim=torch.optim.AdamW(m.parameters(),lr=.00018,weight_decay=.008)
    saved=Path('trained');saved.mkdir(exist_ok=True)
    blocks=[];done=set();recorded=Path('order.json')
    stream='--stream' in sys.argv
    if stream and (saved/'state.pt').exists():
        state=torch.load(saved/'state.pt',map_location='cpu',weights_only=True)
        m.load_state_dict(state['state']);optim.load_state_dict(state['optim']);torch.set_rng_state(state['rng'])
        blocks=state['blocks'];done={mid for block in blocks for mid in block['ids']}
    if not stream:order=json.loads(recorded.read_text())
    while True:
        if stream:
            mids=sorted(f.stem[4:] for f in Path('data').glob('pro-*.json') if f.stem[4:] not in done and not Path('tmp',f.stem[4:]+'.error').exists())
            random.Random(7421+len(blocks)).shuffle(mids)
            if len(mids)<12 and not Path('meta/finish').exists():time.sleep(1);continue
            if not mids:break
            ids=mids[:12]
        else:
            if len(blocks)==len(order):break
            ids=order[len(blocks)]
        usable=[]
        for mid in ids:
            try:load(mid);usable.append(mid)
            except Exception:
                if not stream:raise
                Path('tmp',mid+'.error').write_text(traceback.format_exc())
                print('error',mid,flush=True)
        if not usable:continue
        block=train_block(m,optim,usable);blocks.append(block);done.update(usable)
        torch.save(dict(state=m.state_dict(),optim=optim.state_dict(),blocks=blocks,rng=torch.get_rng_state()),saved/'stage.pt')
        (saved/'stage.pt').replace(saved/'state.pt')
        (saved/'training.json').write_text(json.dumps(blocks,indent=2))
        if stream:recorded.write_text(json.dumps([b['ids'] for b in blocks]))
        print(len(done),'games',len(blocks),'blocks',round(block['loss'],4),flush=True)
    torch.save(dict(state=m.state_dict(),parameters=sum(p.numel() for p in m.parameters()),seed=7421,window=T,classes=CLASSES,epochs=1),saved/'lane-mamba.pt')
    (saved/'calibration.json').write_bytes(Path('initial/calibration.json').read_bytes())
    print('completed',len(done))
if __name__=='__main__':main()
