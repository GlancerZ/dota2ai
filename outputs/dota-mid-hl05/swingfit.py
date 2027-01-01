"""Calibrate the impact clock on confirmed attacks only, then verify fresh games.
Huber regression with a kinematic prior avoids changing any actual reaction time.
"""
from forensics import games,records
from score import *
from arena import BOTS,HERE,BASE,lua,freeze,dumps
import numpy as np,sys
KEYS='point speed period cosine forward moving reach proj ms d height cd since_walk hp'.split()
def extract(m,rs,d):
    for p in [0,1]:
        clocks={(int(a[0]),int(a[1]),int(a[2])):list(map(float,a[3:])) for a in d[p,'V5_SWING']}
        if not clocks:continue
        for r in records(m,rs,d):
            if r['p']!=p or r['kind']!=5 or r['result'] not in ('success','early','tie'):continue
            k=r['step'],r['kind'],r['uid']
            if k not in clocks or 'eta' not in r:continue
            items=clocks[k]
            assert len(items)==len(KEYS)
            yield dict(r,**dict(zip(KEYS,items)))
def load(labels):
    a=[]
    for label in labels:
        f=BASE/label/'swings.csv'
        if f.exists():
            q=list(csv.DictReader(open(f)))
            for r in q:
                for k in [*KEYS,'real_eta','eta']:r[k]=float(r[k])
        else:
            q=[r for record in games(label) for r in extract(*record)]
            if q:write_csv(f,q)
        a.extend(q)
    return a
def feature(r):
    point,speed,period,cosine,forward,moving,reach,proj,ms,d,height,cd,walk,hp=(float(r[k]) for k in KEYS)
    ranged=reach>350
    face=math.acos(max(-1,min(1,cosine)))/math.pi
    close=max(-390,min(390,forward))/300
    drift=max(-350,min(350,moving))/300
    expected=max(0,d-80*close+40*drift)
    travel=max(0,expected-reach)/ms
    stat=max(0,d-reach)/ms
    front=point/speed
    fly=min(expected,reach)/proj if ranged else 0
    clock=max(8/30+travel,cd)+front+fly
    x=[1,*[float(r['hero']==h) for h in BOTS],float(ranged),face,max(0,face-.4),close,drift,
       travel,stat,front-.35,fly,point-front,float(walk<.35),float(height>48),float(height< -48),cd]
    return clock,x
def predict(r,b):
    q,x=feature(r)
    return min(2.2,max(.415,q+float(np.dot(x,b))))
def apply_table(t):
    weights=','.join(str(x) for x in t['beta'])
    return """    local function aimClock(speed,cosine,forward,moving,d,height,walking)
        local turn=math.acos(max(-1,min(1,cosine)))/math.pi
        local close=max(-390,min(390,forward))/300
        local drift=max(-350,min(350,moving))/300
        local expected=max(0,d-80*close+40*drift)
        local travel=max(0,expected-range)/ms
        local stat=max(0,d-range)/ms
        local front=point/speed
        local fly=ranged and min(expected,range)/proj or 0
        local clock=max(8/30+travel,cd)+front+fly
        local terms={1,"""+','.join("bit(name=='"+h+"')" for h in BOTS)+""",bit(ranged),turn,max(0,turn-.4),close,drift,
        travel,stat,front-.35,fly,point-front,bit(walking<.35),bit(height>48),bit(height< -48),cd}
        for i,y in ipairs(terms) do clock=clock+y*empirical[i] end
        return min(2.2,max(.415,clock))
    end
"""
def learn(train,name):
    a=load(train)
    assert len(a)>=200 and set(t['hero'] for t in a)==set(BOTS)
    base,X=zip(*(feature(r) for r in a))
    X=np.array(X);Y=np.array([r['real_eta'] for r in a])-np.array(base)
    w=np.ones(len(a))
    reg=np.array([.04]+[3.5]*6+[1.5]+[2.0]*(X.shape[1]-8))
    for _ in range(12):
        z=X.T*w
        b=np.linalg.solve(z@X+np.diag(reg),z@Y)
        w=np.minimum(1,.065/np.maximum(1e-8,np.abs(Y-X@b)))
    model=dict(training=train,n=len(a),games=len(set(r['match'] for r in a)),beta=np.round(b,7).tolist())
    freeze(HERE/'analysis'/(name+'.json'),dumps(model))
    print(model)
    return model
def validate(test,name):
    t=json.loads((HERE/'analysis'/(name+'.json')).read_bytes());b=t['beta'];a=load(test)
    assert not set(t['training'])&set(test) and len(a)>100
    from verify import LuaRuntime
    vm=LuaRuntime()
    fn=vm.execute("""local max,min=math.max,math.min
local function bit(v) return v and 1 or 0 end
local empirical="""+lua(b)+"""
return function(name,range,point,proj,ms,cd,...)
    local ranged=range>350
"""+apply_table(t)+"""    return aimClock(...)
end""")
    for r in a[::max(1,len(a)//300)]:
        v=fn(r['hero'],*[r[k] for k in 'reach point proj ms cd speed cosine forward moving d height since_walk'.split()])
        assert abs(v-predict(r,b))<1e-6
    results=[]
    for h in ('all',*BOTS):
        u=[r for r in a if r['hero']==h or h=='all']
        if not u:continue
        y=np.array([r['real_eta'] for r in u])
        q=dict(hero=h,n=len(u))
        for key,z in [('prior',[r['eta'] for r in u]),('base',[feature(r)[0] for r in u]),('fit',[predict(r,b) for r in u])]:
            e=np.array(z)-y
            q[key+'_mae_ms']=round(float(abs(e).mean()*1000),1)
            q[key+'_bias_ms']=round(float(np.median(e)*1000),1)
            q[key+'_p90_ms']=round(float(np.quantile(abs(e),.9)*1000),1)
        results.append(q);print(*q.values())
    write_csv(HERE/'analysis'/(name+'_'+'_'.join(test)+'.csv'),results)
def export(parent,child,name):
    t=json.loads((HERE/'analysis'/(name+'.json')).read_bytes())
    root=HERE/'policies';s=(root/(parent+'.lua')).read_text()
    assert 'local function movement(' in s
    key='    local function stampUnit(u)'
    assert s.count(key)==1 and 'local cd=' in s[:s.index(key)]
    s='local empirical='+lua(t['beta'])+'\n'+s.replace(key,apply_table(t)+key)
    key='        local bonus=k==5'
    assert s.count(key)==1
    s=s.replace(key,"""        local speed,cosine,forward,moving=movement(u,p,d)
        local learnedTime=aimClock(speed,cosine,forward,moving,d,p.z-loc.z,t-walkAt+.28)
        eta=eta+(cfg.clockMix or 1.0)*(learnedTime-eta)+(cfg.etaBias or 0)
"""+key)
    freeze(root/(child+'.lua'),s)
if __name__=='__main__':
    cmd,name=sys.argv[1:3]
    if cmd=='learn':learn(sys.argv[3:],name)
    elif cmd=='test':validate(sys.argv[3:],name)
    elif cmd=='policy':export(*sys.argv[3:],name)
