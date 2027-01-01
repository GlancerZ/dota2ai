"""Learn a conditional response from the same crossed self-play samples.
Fit only two additional low-dimensional terms. Check predictions on withheld
matchups and on strictly future generations. New real matches must still compare
the actor with and without the response, against the same rival roster."""
from factor45 import *
from scripts import counterclass
import arms
from forensics import games
MODES=('pooled','range','cross')
def matrix(code,ids,rival):
    far=1.*np.array([1 if h in RANGED else -1 for h in BOTS])
    ordinary=contrasts()[ids]
    # Hero mirrors are excluded. E[opponent group | hero h] = -group(h)/5.
    u=rival+far[ids]/5.
    if code=='pooled':return ordinary
    if code=='range':return np.column_stack([ordinary,u])
    assert code=='cross'
    return np.column_stack([ordinary,u,u*far[ids]])
def fit(raw,keys,code):
    assert code in MODES
    ids=np.array([BOTS.index(r['hero']) for r in raw])
    enemy=np.array([1. if r['opponent'] in RANGED else -1. for r in raw])
    b=matrix(code,ids,enemy)
    x=np.array([[r['dx_'+k] for k in keys] for r in raw])
    d=(b[:,:,None]*x[:,None,:]).reshape(len(ids),-1)
    y=np.clip([r['objective'] for r in raw],-10,10)
    e=np.array([r['epoch'] for r in raw])
    quality=np.array([min(1.,4.8/(1.8+r['se'])) for r in raw])
    penalty=np.diag(np.repeat([28.,69.,*([103.]*6),97.,151.][:b.shape[1]],len(keys)))
    block=np.array([r['block'] for r in raw])
    assert set(block)==set(range(15))
    def solve(ok):
        a=d[ok];v=y[ok]
        w=(.765**(e[ok].max()-e[ok]))*quality[ok]
        def estimate(q):
            return np.linalg.solve((a.T*q)@a+penalty,(a.T*q)@v)
        z=estimate(w)
        return estimate(w*np.minimum(1,3.9/np.maximum(.01,np.abs(v-a@z))))
    def offsets(coef):
        z=coef.reshape(b.shape[1],len(keys))
        return np.stack([matrix(code,np.arange(6),i)[:,8:]@z[8:] for i in (-1.,1.)])
    score=solve(np.ones(len(e),dtype=bool))
    held=np.zeros(len(e));turns=[]
    for j in range(15):
        z=solve(block!=j);held[block==j]=d[block==j]@z
        turns.append(offsets(z))
    forward=np.zeros(len(e))
    for j in range(1,int(e.max())+1):
        use=e==j
        forward[use]=d[use]@solve(e<j)
    checks=[]
    for name,pred,q in [('opp',held,e>=0),('next',forward,e>0)]:
        if not any(q):continue
        err=pred[q]-y[q]
        checks.append(dict(split=name,model=code,n=int(q.sum()),mae=round(float(np.mean(abs(err))),6),
            base_mae=round(float(np.mean(abs(y[q]))),6),rmse=round(float(np.sqrt(np.mean(err**2))),6),
            base_rmse=round(float(np.sqrt(np.mean(y[q]**2))),6),sign=round(float(np.mean(pred[q]*y[q]>0)),6)))
    sd=np.std(np.stack(turns),axis=0)*np.sqrt(14.)
    slopes=offsets(score)
    adjust=slopes/(1+(.68*sd/(.075+np.abs(slopes)))**2)
    return slopes,sd,adjust,checks
def read_history(trainer):
    assert re.fullmatch('[a-z][a-z_0-9]{1,20}',trainer)
    folder=LEARN/trainer
    study=json.loads((folder/'design.json').read_bytes())
    hist=[]
    with open(folder/'effects.csv') as f:
        for s in csv.DictReader(f):
            hist.append({k:(v if k in ('hero','opponent') else int(v) if k in ('block','epoch') else float(v)) for k,v in s.items()})
    assert len(hist)==30*study['rounds'] and len({(x['epoch'],x['block'],x['hero']) for x in hist})==len(hist)
    # Ensure no stale training records or crossover into held-out testing.
    for j in range(study['rounds']):
        obj=json.loads((folder/('generation%02d.json'%j)).read_bytes())
        did=trainer+'_g%02d'%j
        assert obj['source']==sha((BASE/did/'plan.json').read_bytes())
        assert len(rows(did))==240
    return hist,study
def offset_table(trainer,parent,code='cross',rate=.77):
    history,study=read_history(trainer)
    bounds=study['bounds'];keys,init,low,high,span=schema(parent,bounds)
    assert keys==study['keys']
    tested=[];book=[];selected=None
    for name in MODES:
        slopes,sd,adjust,checks=fit(history,keys,name)
        if code==name:selected=slopes,sd,adjust
        tested+=checks
    slopes,sd,adjust=selected
    # Preserve exactly the unconditioned, pair-frequency weighted center before
    # clipping. Bound both departures, including those of a rare opposite class.
    offset=np.zeros_like(slopes)
    for i,h in enumerate(BOTS):
        values=adjust[:,i,:]
        weights=[.6,.4] if h in RANGED else [.4,.6]
        deviation=values-np.average(values,axis=0,weights=weights)
        shift=rate*deviation/.30
        denom=np.maximum(1.,np.max(np.abs(shift),axis=0)/.79)
        offset[:,i,:]=shift/denom
        assert np.max(np.abs(np.average(offset[:,i,:],axis=0,weights=weights)))<1e-8
    proposed=np.round(np.clip(init+span*offset,low,high),5)
    for lane in range(2):
        for i,h in enumerate(BOTS):
            for j,k in enumerate(keys):
                book.append(dict(trainer=trainer,hero=h,enemy=['melee','ranged'][lane],term=k,
                    inherited=float(init[i,j]),proposed=float(proposed[lane,i,j]),
                    slope=round(float(slopes[lane,i,j]),6),uncertainty=round(float(sd[lane,i,j]),6),
                    offset=round(float(offset[lane,i,j]),5)))
    return book,tested
def evaluate(trainer,base=None):
    p=retrieve(base or trainer)
    book,checked=offset_table(trainer,p)
    for q in checked:print(trainer,*q.values())
    write_csv(LEARN/trainer/'range_metrics.csv',checked)
    write_csv(LEARN/trainer/'range_proposal.csv',book)
    return checked
def propose(base,learners,tag,model='cross',rate=.77):
    p=retrieve(base)
    assert not any('vsShooter' in assign(p,h) for h in BOTS)
    src=counterclass.augment(configuration(p['source']))
    name='code_'+tag
    freeze(HERE/'policies'/(name+'.lua'),src)
    q=change(p,source=name)
    memo={};tests=[];data=[]
    for trainer in learners.split('+'):
        book,stat=offset_table(trainer,p,model,float(rate))
        tests.extend(dict(trainer=trainer,**r) for r in stat)
        for row in book:
            h,v,k=row['hero'],row['enemy'],row['term']
            assert 'cfg.'+k in src
            # If two optimizers share a term, use the later experiment only.
            memo[h,v,k]=row
    for h in BOTS:
        def select(lane):
            return {k:r['proposed'] for (hero,v,k),r in memo.items() if hero==h and v==lane}
        first=select('melee');last=select('ranged')
        assert set(first)==set(last) and first
        q=change(q,[h],vsShooter=last,vsMelee=first)
    write_csv(HERE/'analysis'/(tag+'_slopes.csv'),list(memo.values()))
    write_csv(HERE/'analysis'/(tag+'_cv.csv'),tests)
    return snapshot_actor(tag,q,'First observed attack range, '+model+' from crossed self-play. Scale '+str(rate),[base]+learners.split('+'))
def trial(base,learners,tag,seed,model='cross',rate=.77,n=2):
    profile=propose(base,learners,tag,model,float(rate))
    ref=retrieve(base)
    arms.run_study(tag,ref,dict(trial=alter(profile,traceBand=True)),BOTS,BOTS,int(seed),int(n),rival=ref)
    return report(tag)
def report(tag):
    data=[]
    for case,players,log in games(tag):
        for i,u in enumerate(players):
            trace=log[i,'V5_BAND']
            if u['policy']!='trial':
                assert not trace
                continue
            assert len(trace)<=1
            data.append(dict(match=case['match'],seat=i,hero=u['hero'],opponent=u['opponent'],
                step=int(trace[0][0]) if trace else -1,visible_class=int(trace[0][1]) if trace else -1,
                expected_class=int(u['opponent'] in RANGED)))
    assert data
    print('Actual class coverage',len(data),sum(x['visible_class']==x['expected_class'] for x in data))
    write_csv(BASE/tag/'response.csv',data)
    return data
def test():
    counterclass.test()
    from verify import LuaRuntime
    LuaRuntime().compile(counterclass.augment(configuration('mix_levelup')))
    actor=retrieve('levelup')
    keys,start,low,high,span=schema(actor,limits('combat',actor))
    history=[]
    for epoch in range(6):
        c,actors=design(start,low,high,span,27000000,epoch,actor,keys)
        outcome=[]
        for m in c:
            for i,v in enumerate(m['sides']):
                other=m['sides'][1-i]
                z=assign(actors[v['policy']],v['hero'])
                sign=1 if other['hero'] in RANGED else -1
                x=22+3.*(z['trade']-1.34)*sign+2*i
                outcome.append(dict(v,seat=i,block=m['block'],seed=m['seed'],foe=other['policy'],opponent=other['hero'],
                    lh=x,lh3=10,deny=3,opp_lh=16,xp=2000,low_pct=4,deaths=0,kills=0,netgold=0,netxp=0))
        history+=outcomes(c,actors,outcome,epoch,keys,span)
    _,_,base,checks=fit(history,keys,'pooled')
    _,_,cross,test=fit(history,keys,'cross')
    assert not np.any(base) and test[0]['mae']<checks[0]['mae'] and test[1]['mae']<checks[1]['mae']
    assert np.all(cross[0,:,keys.index('trade')]<0) and np.all(cross[1,:,keys.index('trade')]>0)
    print('Synthetic class directions passed. Observed-identity guard and first sight behavior verified.')
if __name__=='__main__':
    cmd,*args=sys.argv[1:]
    {'test':test,'cv':evaluate,'trial':trial,'report':report}[cmd](*args)
