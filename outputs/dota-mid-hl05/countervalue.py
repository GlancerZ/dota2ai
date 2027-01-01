"""Learn score changes from real randomized in-game decisions.
Train a shallow table of conditional treatment effects. For each observed target
propensity is 1/2, known by design. Hold out whole games and cluster uncertainty by game.
Estimates on prior trajectories do not forecast a full change of policy."""
from choice37 import *
import math
FEATURES=choice.fields
def table(x,y,minimum,depth,seed,limit=None):
    # Propose a single cut per node by pooled squared-error reduction.
    # Randomized feature restriction and game bagging reduce sensitivity to one matchup.
    rng=np.random.default_rng(seed)
    def fit(i,remaining):
        leaf=(float(y[i].mean()),len(i))
        if len(i)<minimum*2 or remaining==0:return leaf
        parent=y[i].sum()
        best=0;estimate=None
        width=x.shape[1] if limit is None else limit
        for j in rng.choice(x.shape[1],size=width,replace=False):
            u=i[np.argsort(x[i,j],kind='stable')]
            splits=np.flatnonzero((x[u[1:],j]-x[u[:-1],j])>1e-5)+1
            splits=splits[(splits>=minimum)&(splits<=len(i)-minimum)]
            if not len(splits):continue
            if len(splits)>45:splits=splits[np.linspace(0,len(splits)-1,45).astype(int)]
            a=np.cumsum(y[u])[splits-1];b=parent-a
            gain=(a*a)/splits+b*b/(len(i)-splits)-parent**2/len(i)
            c=int(np.argmax(gain));value=float(gain[c])
            if value>best:
                s=int(splits[c])
                cut=float((x[u[s-1],j]+x[u[s],j])*.5)
                best=value;estimate=(int(j),cut,u[:s],u[s:])
        if estimate is None or best<.07:return leaf
        k,cut,u,v=estimate
        return (k,cut,fit(u,remaining-1),fit(v,remaining-1))
    return fit(np.arange(len(y)),depth)
def infer(tree,x,shrink=0):
    out=np.zeros(len(x))
    def visit(nodes,i):
        if len(nodes)==2:
            mu,n=nodes;out[i]=mu*n/(n+shrink);return
        col,cut,yes,no=nodes;left=x[i,col]<=cut
        visit(yes,i[left]);visit(no,i[~left])
    visit(tree,np.arange(len(x)))
    return out
def encode(trees,shrink):
    rows=[]
    def visit(t):
        i=len(rows)+1;rows.append(None)
        if len(t)==2:
            mu,n=t;rows[i-1]=[0,mu*n/(n+shrink),n]
        else:
            j,c,p,q=t;rows[i-1]=[j+1,c,visit(p),visit(q)]
        return i
    roots=[visit(t) for t in trees]
    return ('local uplift='+lua(rows)+'\nlocal branches='+lua(roots)+'''
local function preferAttack(x)
    local sum=0
    for _,start in ipairs(branches) do
        local row=uplift[start]
        while row[1]~=0 do row=uplift[(x[row[1]]<=row[2]) and row[3] or row[4]] end
        sum=sum+row[2]
    end
    return sum/#branches
end
''')
def model(x,a,y,game,seed=7761,length=15):
    # Fit the pooled expected outcome on other games as a control variate.
    f=game%4;res=np.zeros(len(x));pred=[]
    for k in range(4):
        tests=f==k;use=~tests
        pooled=table(x[use],y[use],max(45,len(x)//210),5,seed+k)
        res[tests]=y[tests]-infer(pooled,x[tests])
        pred.append(pooled)
    effect=2*(2*a-1)*res
    rng=np.random.default_rng(seed)
    games=np.unique(game)
    options=[]
    leaf=max(75,int(len(x)*.010))
    for j in range(length):
        use=np.isin(game,rng.choice(games,int(len(games)*.83),replace=False))
        options.append(table(x[use],effect[use],leaf,5,seed+j,19))
    return options,table(x,y,max(45,len(x)//215),5,seed),leaf//2
def interval(values,seed=713):
    rng=np.random.default_rng(seed);n=len(values)
    assert n
    v=np.asarray(values)
    sims=v[rng.integers(0,n,(2500,n))].mean(1)
    return tuple(float(round(x,5)) for x in [np.mean(v),*np.quantile(sims,[.025,.975])])
def estimate(x,a,y,g,prop,pooled,hold,threshold=.055):
    base=x[:,0].astype(int)
    policy=np.where(prop>threshold,1,np.where(prop<-threshold,0,base))
    groups=np.unique(g[hold])
    rows=[]
    for label,eligible in [('all',a>=0),('farm',x[:,1]==0),('deny',x[:,1]>0),
             ('ranged',x[:,2]>0),('melee',x[:,2]==0),('sooner',base==0),('wait',base==1)]:
        i=hold&eligible;changed=i&(policy!=base)
        assert np.any(i)
        gain=(policy-base)*2*(a*2-1)*(y-infer(pooled,x))
        diff=np.array([gain[i&(g==k)].sum()/2 for k in groups])
        mu,lo,hi=interval(diff)
        rows.append(dict(group=label,n=int(i.sum()),changes=int(changed.sum()),
            per_seat=round(float(changed.sum())/(2*len(groups)),4),delta=mu,lo=lo,hi=hi))
    return rows
def train(tag='choice37',name='advantage1'):
    assert not tag.startswith(('exam','extended','stress'))
    folder=BASE/tag
    allgames=json.loads((folder/'plan.json').read_text())['cases']
    group={m['match']:j for j,m in enumerate(allgames)}
    assert len(group)>=180
    with gzip.open(folder/'windows.csv.gz','rt') as file:raw=[r for r in csv.DictReader(file) if r['status']=='use']
    game=np.asarray([group[r['match']] for r in raw])
    # Each complete group of 4 contains both seat assignments. Stratify by
    # both sides per matchup, holding one in four full games out at rotation.
    hold=(game%4)==((game//4+game//60)%4)
    use=~hold
    assert not set(game[hold])&set(game[use])
    x=np.asarray([[float(r[k]) for k in FEATURES] for r in raw])
    a=np.asarray([int(r['arm']) for r in raw]);y=np.asarray([float(r['reward']) for r in raw])
    assert set(a)=={0,1} and len(raw)>3000
    assert .45<a.mean()<.55 and np.isfinite(x).all()
    trees,pooled,shrink=model(x[use],a[use],y[use],game[use])
    text=encode(trees,shrink)
    vm=LuaRuntime();fn=vm.execute(text+'\nreturn preferAttack')
    scores=np.mean([infer(t,x,shrink) for t in trees],axis=0)
    assert np.allclose(scores[hold],[fn(vm.table_from(row.tolist())) for row in x[hold]],atol=1e-8)
    zm=estimate(x,a,y,game,scores,pooled,hold)
    freeze(HERE/'policies'/(name+'.lua'),text)
    summary=dict(source=tag,score=name,inputs=FEATURES,learn=int(use.sum()),validation=int(hold.sum()),
        train_games=len(np.unique(game[use])),hold_games=len(np.unique(game[hold])),
        policy_floor=.055,threshold_fixed=True,coin=float(a.mean()),shrink=shrink,
        sample_hash=sha((folder/'windows.csv.gz').read_bytes()),lua_hash=sha(text.encode()),
        summary=zm,vote=trees)
    freeze(HERE/'analysis'/(name+'.json'),dumps(summary))
    write_csv(HERE/'analysis'/(name+'.csv'),zm)
    print(tag,name,len(x),int(hold.sum()),'hold rows',len(text),'lua bytes')
    for r in zm:print(r)
    return text
def make(base,tag,forest='advantage1',threshold=.055,heroes=BOTS):
    source='code_'+tag;ref=retrieve(base)
    merged=choice.augment(configuration(ref['source']),configuration(forest))
    LuaRuntime().compile(merged);freeze(HERE/'policies'/(source+'.lua'),merged)
    q=change(ref,list(heroes),source=source,chooseNow=True,choiceValue=float(threshold))
    return snapshot_actor(tag,q,'Per-window margin learned on randomized self-play '+forest,[base])
def compare(base,tag,seed,forest='advantage1',threshold=.055,n=2):
    ref=retrieve(base);p=make(base,tag,forest,threshold)
    check(dict(r=ref,p=p))
    return matched(ref,p,tag,int(seed),n=int(n))
def test():
    rng=np.random.default_rng(20)
    n=11000;x=rng.normal(size=(n,len(FEATURES)));a=rng.integers(0,2,n);game=np.arange(n)//40
    x[:,:3]=rng.integers(0,2,(n,3))
    y=.2*x[:,3]+(x[:,4]>.01)*.6*a-(x[:,4]<=.01)*.6*a+rng.normal(size=n)*.25
    use=game%5!=0
    t,p,r=model(x[use],a[use],y[use],game[use],length=5)
    vm=LuaRuntime();code=encode(t,r);fn=vm.execute(code+'\nreturn preferAttack')
    scores=np.mean([infer(q,x,r) for q in t],axis=0)
    assert np.allclose(scores[~use],[fn(vm.table_from(row.tolist())) for row in x[~use]],atol=1e-8)
    assert np.mean((scores[~use]>0)==(x[~use,4]>.01))>.96
    assert estimate(x,a,y,game,scores,p,~use)[0]['lo']>0
    LuaRuntime().compile(choice.augment(configuration('code_flight14'),code))
    print('Synthetic unit test only. Both effect signs and held-out Lua scoring agree.')
if __name__=='__main__':
    for op in sys.argv[1:]:
        cmd,*args=op.split(':')
        {'test':test,'fit':train,'compare':compare}[cmd](*args)
