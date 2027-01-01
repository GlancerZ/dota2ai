"""Pre-match split for follow-up timing models. Whole later blocks test covariate shift."""
from trees import *
from pathlib import Path
def stack(labels):
    out=[]
    for label in labels:
        assert label.startswith(('timed','self','impact','learn','spell4','space3','pro5','tp3','teach','tempo','skilltrain'))
        with gzip.open(HERE/'analysis'/(label+'-windows.csv.gz'),'rt') as f:
            for r in csv.DictReader(f):
                x=features(r)
                if not (x[4]<4 and -.95<x[0]<2.1 and r['actual']!='duplicate'):continue
                y=int(r['label']);after=float(r['next'])
                n=-1 if after<0 else (0 if after==0 else 1 if after<=float(r['dmg']) else 2)
                out.append((x,y,n,r['match'],r['uid']+'-'+r['player'],r['hero'],int(r['kind'])))
    counts=co.Counter((r[3],r[4]) for r in out)
    wt=np.array([min(1,(8/counts[r[3],r[4]])**.5) for r in out])
    return np.array([q[0] for q in out]),np.array([q[1] for q in out]),np.array([q[2] for q in out]),wt,out
def vmref(text):
    from lupa.lua51 import LuaRuntime
    vm=LuaRuntime()
    fn=vm.execute(text+'\nreturn timing')
    return lambda X:np.array([fn(vm.table_from(x.tolist())) for x in X])
def train2(train,hold,name,depth=7,ntrees=11):
    assert not set(train)&set(hold)
    x,y,n,w,raw=stack(train)
    xx,yy,nn,ww,obs=stack(hold)
    tree=fit(x,y,w,n_trees=ntrees,depth=depth)
    source=render(tree)
    estimate=predict(tree,xx)
    assert (np.abs(vmref(source)(xx[::7])-estimate[::7])<1e-6).all()
    old=(HERE/'policies/timing1.lua').read_text()
    earlier=vmref(old)(xx)
    near=(xx[:,0]>0)&(xx[:,0]<1.3)
    qualityBy={}
    for nm,sel in [('all',np.ones(len(yy),bool)),('close',near),('enemy_close',near&(xx[:,15]==0)),('ranged_close',near&(xx[:,14]>0)),('melee_close',near&(xx[:,14]==0)),('contest',near&(xx[:,12]>.4))]:
        qualityBy[nm]=dict(old=quality(yy[sel],earlier[sel]),new=quality(yy[sel],estimate[sel]))
    # A separate study of predictability one additional decision later. Some outcomes
    # are censored by own early damage. Do not conflate these two sets of labels.
    sel=n>=0
    f=fit(x[sel],n[sel],w[sel],n_trees=ntrees,depth=depth)
    s1=render(f)
    mask=(nn>=0)&near
    p=predict(f,xx[mask])
    meta=dict(train=train,holdout=hold,training_games=len(set(q[3] for q in raw)),
              test_games=len(set(q[3] for q in obs)),train_n=len(y),test_n=len(yy),
              n_trees=ntrees,depth=depth,features=NAMES,now_sha=sha(source.encode()),future_sha=sha(s1.encode()),
              metrics=qualityBy,next_complete_case_training=int(sel.sum()),next_complete_case_test=quality(nn[mask],p))
    for f,text in [(HERE/'policies'/(name+'.lua'),source),(HERE/'policies'/(name+'wait.lua'),s1),
                   (HERE/'analysis'/(name+'.json'),json.dumps(meta,indent=2)+'\n')]:
        if f.exists():assert f.read_text()==text
        else:f.write_text(text)
    print(meta)
if __name__=='__main__':train2(['impact','self01','timed'],['timedfire'],'timing2')
