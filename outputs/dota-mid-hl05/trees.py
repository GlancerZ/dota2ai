"""Small empirical timing trees for longitudinal free-swing predictions.
No neural network or external learning package. Split by match before any fitting.
"""
from pathlib import Path
import numpy as np,sys,json,csv,gzip,collections as co
from arena import HERE,BASE,sha
from score import write_csv
NAMES=['z','z_pre','z_post','remaining','h','eta','slide','spread','delta','air','urgency','count','risk','walk','ranged','own','level','dmg','distance']
# Inputs available at the decision. Pre/post are from forecast, not future observations.
LUA_FEATURES='''local function features(h,dmg,eta,pre,raw,post,slope,air,first,n,risk,extra,ranged,k,height,d)
    local z=(h-.76*raw-.24*slope*eta)/dmg
    return {z,(h-pre)/dmg,(h-post)/dmg,(h-raw)/dmg,h/dmg,eta,slope*eta/dmg,(post-pre)/dmg,
        (slope*eta-raw)/dmg,air/dmg,first-eta,n,risk,extra,ranged and 1 or 0,k==6 and 1 or 0,
        height,dmg,d}
end
'''
def features(r):
    h,dm,e,pre,raw,post,slope,air,first,n,risk,extra,rg,k,level,d=[float(r[j]) for j in
        ('hp','dmg','eta','pre','raw','post','slope','air','first','n','risk','extra','ranged','kind','elevation','distance')]
    return [(h-.76*raw-.24*slope*e)/dm,(h-pre)/dm,(h-post)/dm,(h-raw)/dm,h/dm,e,slope*e/dm,
            (post-pre)/dm,(slope*e-raw)/dm,air/dm,first-e,n,risk,extra,rg,float(k==6),level,dm,d]
def data(labels):
    out=[]
    for label in labels:
        assert label.startswith(('impact','self','train','learn'))
        path=HERE/'analysis'/(label+'-windows.csv.gz')
        with gzip.open(path,'rt') as f:
            for r in csv.DictReader(f):
                x=features(r)
                if x[4]<4 and -.9<x[0]<2 and r['actual']!='duplicate':
                    out.append((x,int(r['label']),r['match'],r['uid']+'-'+r['player'],r['actual']))
    X=np.array([q[0] for q in out]);Y=np.array([q[1] for q in out]);fold=np.array([int(sha(r[2].encode())[:5],16)%5 for r in out])
    # Consecutive states of the same creep are correlated. Temper repeated measurements.
    counts=co.Counter((r[2],r[3]) for r in out)
    weight=np.asarray([1/max(1,counts[r[2],r[3]]/8)**.5 for r in out])
    return X,Y,fold,weight,out
def fit(X,Y,weight,n_trees=9,depth=6,seed=71516):
    rng=np.random.default_rng(seed)
    bins=[np.unique(np.quantile(x,np.arange(1,64)/64)) for x in X.T]
    design=np.stack([np.searchsorted(b,x,side='left') for b,x in zip(bins,X.T)]).astype(int)
    def tree(i,wt,levels):
        y=Y[i];w=wt[i]
        c=np.bincount(y,weights=w,minlength=3)
        total=c.sum()
        pi=(c+.3)/(total+.9)
        leaf=[-1,*[round(float(p),6) for p in pi]]
        if levels==0 or len(i)<100 or max(pi)>.996:return leaf
        best=(total*pi.dot(pi)+.28,None)
        for f in rng.choice(X.shape[1],size=10,replace=False):
            j=design[f,i]
            groups=np.bincount(j*3+y,weights=w,minlength=65*3).reshape(65,3)
            left=groups.cumsum(axis=0)[:-1];right=c-left
            count=left.sum(axis=1)
            ok=(count>=28)&(total-count>=28)
            gain=(left**2).sum(axis=1)/np.maximum(1,count)+(right**2).sum(axis=1)/np.maximum(1,total-count)
            gain[~ok]=-1
            a=int(np.argmax(gain))
            if gain[a]>best[0]:best=(gain[a],(int(f),a))
        if best[1] is None:return leaf
        f,a=best[1];part=design[f,i]<=a
        return [f,round(float(bins[f][a]),8),tree(i[part],wt,levels-1),tree(i[~part],wt,levels-1)]
    return [tree(np.arange(len(Y)),weight*rng.uniform(.25,1.75,len(Y)),depth) for _ in range(n_trees)]
def predict(forest,X):
    S=np.zeros((len(X),3))
    def add(node,idx):
        f,c,left,right=node
        if f<0:S[idx]+=node[1:];return
        mask=X[idx,f]<=c
        add(left,idx[mask]);add(right,idx[~mask])
    for node in forest:add(node,np.arange(len(X)))
    return S/len(forest)
def render(trees):
    buf=[]
    def visit(a):
        k=len(buf)+1
        if a[0]==-1:buf.append([0,*a[1:]]);return k
        buf.append([])
        l=visit(a[2]);r=visit(a[3])
        buf[k-1]=[a[0]+1,a[1],l,r]
        return k
    heads=[visit(n) for n in trees]
    return LUA_FEATURES+'local nodes={\n'+''.join('{'+','.join(map(str,line))+'},\n' for line in buf)+'}\nlocal roots={'+','.join(map(str,heads))+'}\n'+'''local function timing(x)
    local gone,window,early=0,0,0
    for _,root in ipairs(roots) do
        local row=nodes[root]
        while row[1]~=0 do
            row=nodes[(x[row[1]]<=row[2]) and row[3] or row[4]]
        end
        gone=gone+row[2];window=window+row[3];early=early+row[4]
    end
    return gone/#roots,window/#roots,early/#roots
end
'''
def quality(y,p):
    target=np.eye(3)[y]
    return dict(n=int(len(y)),brier=round(float(((target-p)**2).sum(axis=1).mean()),6),
       correct=round(float((np.argmax(p,axis=1)==y).mean()),5),
       window_brier=round(float(((target[:,1]-p[:,1])**2).mean()),5))
def train(labels,name):
    X,Y,F,W,raw=data(labels)
    train=F!=0;test=F==0
    assert len(Y)>2000 and test.sum()>300
    forest=fit(X[train],Y[train],W[train])
    proba=predict(forest,X[test])
    # Simple calibration by z bands alone is competitive; report before exporting.
    bins=np.arange(-.5,1.7001,.08)
    b=np.searchsorted(bins,X[:,0]);prior=np.zeros((len(bins)+1,3))
    for j in range(len(prior)):
        c=np.bincount(Y[train&(b==j)],minlength=3)+.33
        prior[j]=c/c.sum()
    base=prior[b[test]]
    results={}
    for label,mask in [('all',np.ones(test.sum(),bool)),('near', (X[test,0]>0)&(X[test,0]<1.3)),
                       ('enemy',X[test,15]==0),('ally',X[test,15]==1)]:
        results[label]={'band':quality(Y[test][mask],base[mask]),'trees':quality(Y[test][mask],proba[mask])}
    source=render(forest)
    # Verify that the exported Lua table gives exactly the same scores on held-out observations.
    from lupa.lua51 import LuaRuntime
    vm=LuaRuntime()
    fn=vm.execute(source+'\nreturn timing')
    for i in range(0,len(proba),max(1,len(proba)//500)):
        assert np.max(np.abs(proba[i]-fn(vm.table_from(X[test][i].tolist()))))<1e-6
    meta=dict(labels=labels,train_n=int(sum(train)),valid_n=int(sum(test)),
              train_games=len(set(r[2] for i,r in enumerate(raw) if train[i])),
              valid_games=len(set(r[2] for i,r in enumerate(raw) if test[i])),
              features=NAMES,trees=len(forest),metrics=results,sha=sha(source.encode()))
    (HERE/'analysis'/(name+'.json')).write_text(json.dumps(meta,indent=2)+'\n')
    (HERE/'policies'/(name+'.lua')).write_text(source)
    print(meta)
    return forest
if __name__=='__main__':train(sys.argv[2:],sys.argv[1])
