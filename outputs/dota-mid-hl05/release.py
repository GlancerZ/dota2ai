"""Visible creep animation -> next release table. Fit only on re-acquired attacks;
unchanged targets usually have an accurate periodic clock already."""
from motion import *
from statistics import median
import itertools
def population(a):
    return [r for r in a if r['elapsed']>r['period']+.055 and r['cycle']>=0 and r['confirmed'] and r['distance']<r['reach']+130]
def band(r):return min(19,int(r['cycle']*20.0))
def code(r):return r['kind']+'_'+str(int(r['activity']))
def tune(group):
    # Smooth the error around a measured attack point using neighbouring buckets.
    # The observed animation cycle is a fraction of the current period.
    t={}
    for k in sorted(set(map(code,group))):
        u=[r for r in group if code(r)==k]
        if len(u)<85:continue
        arr=[]
        for j in range(20):
            q=[r for r in u if band(r)==j]
            if len(q)<16:
                arr.append(-1)
                continue
            shift=[r['release']+r['cycle']*r['period']-r['point'] for r in q]
            estimate=median(shift)
            residual=np.mean([abs(r['release']-max(0,r['point']-r['cycle']*r['period']+estimate)) for r in q])
            prior=np.mean([abs(r['release']-r['prior']) for r in q])
            if prior-residual>.063 and residual<.105:arr.append(round(float(estimate),5))
            else:arr.append(-1)
        if any(x!=-1 for x in arr):t[k]=arr
    return t
def estimate(t,r):
    row=t.get(code(r))
    if not row or row[band(r)]==-1:return r['prior']
    return max(0,r['point']-r['cycle']*r['period']+row[band(r)])
def learn(label='clock10',name='release1'):
    a=population(frames(label))
    test_names=sorted(set(r['match'] for r in a))[::4]
    train=[r for r in a if r['match'] not in test_names]
    test=[r for r in a if r['match'] in test_names]
    t=tune(train)
    result=[]
    for k in ['all','melee','ranged','tower']:
        u=[r for r in test if k=='all' or r['kind']==k]
        if not u:continue
        scores=dict(kind=k,n=len(u),changed=sum(r['prior']!=estimate(t,r) for r in u))
        for what,f in [('prior',lambda r:r['prior']),('learned',lambda r:estimate(t,r))]:
            e=[f(r)-r['release'] for r in u]
            scores[what+'_bias']=round(np.median(e)*1000,1).item()
            scores[what+'_mae']=round(np.mean(np.abs(e))*1000,1).item()
            scores[what+'_p90']=round(np.quantile(np.abs(e),.9)*1000,1).item()
        print(scores)
        result.append(scores)
    freeze(HERE/'analysis'/(name+'.json'),dumps(dict(trial=label,train=len(train),heldout=test_names,
        test=len(test),table=t,results=result,program=sha(Path(__file__).read_bytes()))))
    return t
def augment(s,name='release1'):
    data=json.loads((HERE/'analysis'/(name+'.json')).read_text())
    k='                if release<-.055 then release=source:GetAttackPoint()+max(0,d-r)/325 end'
    assert s.count(k)==1
    s='local releaseClock='+lua(data['table'])+'\n'+s
    return s.replace(k,"""                if release<-.055 then
                    local point=source:GetAttackPoint()
                    release=point+max(0,d-r)/325
                    if source.GetAnimCycle and source.GetAnimActivity and cfg.useMotion~=false then
                        local class=r<320 and 'melee' or (r>=650 and 'tower' or 'ranged')
                        local row=releaseClock[class..'_'..tostring(source:GetAnimActivity())]
                        if row then
                            local phase=source:GetAnimCycle()
                            local delta=row[min(20,math.floor(20*phase)+1)]
                            if delta and delta~=-1 and phase>=0 and phase<=1 then
                                local new=max(0,point-phase*period0+delta)
                                release=release+(cfg.motionMix or 1)*(new-release)
                            end
                        end
                    end
                end""")
if __name__=='__main__':learn()
