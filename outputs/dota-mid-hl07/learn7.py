"""On-policy, clipped policy gradient with a cross-fitted per-option value baseline."""
from network import *
from credit import LABELS,WINDOWS,samples,games
def advantage(x,head,r,groups):
    # Keep every decision of both players in a particular match in the same fold.
    # Baselines see only pre-decision features and never the sampled action.
    v=torch.zeros_like(r)
    for h in range(5):
        mask=head==h
        for fold in range(4):
            train=mask & (groups!=fold);test=mask & (groups==fold)
            if not test.any():continue
            z=x[train].double();y=r[train].double()
            avg=z.mean(0)
            z=z-avg
            reg=30 if h==0 else 95
            coef=torch.linalg.solve(z.T@z+torch.eye(x.shape[1]).double()*reg,z.T@(y-y.mean()))
            v[test]=((x[test].double()-avg)@coef+y.mean()).float()
    a=r-v
    for h in range(5):
        mask=head==h
        a[mask]=(a[mask]/a[mask].std().clamp_min(.35)).clamp(-2.6,2.6)
    return v,a

def optimize(data,old):
    def tensor(k):return torch.tensor(np.asarray([s[k] for s in data]),dtype=torch.float32)
    x=tensor('x');head=tensor('head').long();act=tensor('action');p=tensor('prob');r=tensor('reward')
    splits=torch.tensor([(int(s['game'].split('-')[1])//2)%4 for s in data])
    assert torch.isfinite(x).all() and torch.isfinite(r).all()
    n=len(x);ix=torch.arange(n)
    policy=Actor().load(old)
    deviation=(policy(x)[ix,head]-p).detach().abs().max().item()
    assert deviation<1e-5,deviation
    # Fit in normalized coordinates, then fold the affine transform into the exported weights.
    mu=x.mean(0);std=x.std(0).clamp_min(.20)
    z=(x-mu)/std
    with torch.no_grad():
        policy.hidden.bias.add_(policy.hidden.weight@mu)
        policy.hidden.weight.mul_(std)
    baseline,adv=advantage(z,head,r,splits)
    weight=torch.zeros(n)
    for h,percent in enumerate([.40,.22,.105,.125,.15]):
        mask=head==h
        assert 0<act[mask].mean()<1
        weight[mask]=percent/mask.sum()
    opt=torch.optim.Adam(policy.parameters(),lr=.013)
    def objective():
        q=policy(z)[ix,head]
        ratio=torch.where(act.bool(),q/p,(1-q)/(1-p))
        loss=-torch.minimum(ratio*adv,ratio.clamp(.78,1.22)*adv)
        entropy=-q*q.log()-(1-q)*(1-q).log()
        kl=p*(p/q).log()+(1-p)*((1-p)/(1-q)).log()
        return ((loss+.32*kl-.012*entropy)*weight).sum(),q,kl
    checkpoints=[]
    for epoch in range(17):
        loss,_,_=objective()
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(policy.parameters(),.6);opt.step()
        with torch.no_grad():
            objective_value,_,kl=objective()
            worst=max(kl[head==j].mean().item() for j in range(5))
            if worst<=.044:
                checkpoints.append((float(objective_value),epoch+1,copy.deepcopy(policy.state_dict())))
    assert checkpoints
    _,epoch,state=min(checkpoints,key=lambda a:a[0])
    policy.load_state_dict(state)
    with torch.no_grad():
        _,q,kl=objective()
        policy.hidden.weight.div_(std)
        policy.hidden.bias.sub_(policy.hidden.weight@mu)
        assert torch.max(abs(policy(x)[ix,head]-q))<1e-5
    report=[]
    for h,name in enumerate(LABELS):
        m=head==h;yes=m & (act==1);no=m & (act==0)
        report.append(dict(option=name,samples=int(m.sum()),takes=int(yes.sum()),seconds=WINDOWS[h],
          p_old=float(p[m].mean()),p_new=float(q[m].mean()),p_std=float(q[m].std()),
          mean_abs_shift=float(abs(q[m]-p[m]).mean()),kl=float(kl[m].mean()),
          reward_accept=float(r[yes].mean()),reward_defer=float(r[no].mean()),
          estimated_advantage_diff=float(adv[yes].mean()-adv[no].mean())))
    return policy,dict(epochs=epoch,max_error=deviation,decisions=len(data),heads=report)
def train(tag,new,partial=False):
    spec=json.loads((store/tag/'schedule.json').read_text())
    assert spec['mode']=='train'
    old=spec['model']
    data=samples(tag,partial)
    learner,report=optimize(data,old)
    summary=dict(report,parent=old,model=new,from_tag=tag,games=len(set(q['game'] for q in data)),
      schedule=sha((store/tag/'schedule.json').read_bytes()),sources={k:sha((HERE/k).read_bytes()) for k in ['credit.py','network.py','learn7.py']})
    print(tag,old,'->',new,summary['games'],summary['epochs'],summary['decisions'],summary['max_error'])
    for d in report['heads']:
        print(d['option'],d['samples'],*[round(d[k],4) for k in ('p_old','p_new','p_std','reward_accept','reward_defer','kl')])
    if not partial:
        learner.export(new)
        freeze(models/(new+'.train.json'),dumps(summary))
    return learner,summary
if __name__=='__main__':train(sys.argv[1],sys.argv[2],'partial' in sys.argv)
