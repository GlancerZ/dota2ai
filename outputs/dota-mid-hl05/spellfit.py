"""Calibrate travel and release times on landed abilities, then validate on later matches.
Total delay includes policy latency. A positive collision radius accounts for an effect
arriving before its center reaches the center of the creep. No parameters affect clocks.
"""
import csv,json
from castclock import *
from arena import dumps,freeze,lua
from pathlib import Path
from statistics import median
# Values are physical regularization centers, not rules for scoring a result.
ANCHORS={'arrow':(3000,1.30,145), 'orb':(750,.409,225), 'pulse':(1200,.29,165),
    'breathe':(1050,.58,240), 'fist':(0,.418,0), 'raze':(0,.865,0), 'rift':(0,.43,0)}
def tag(k):return 'raze' if k.startswith('raze') else k
def load(labels):
    out=[]
    for key in labels:
        p=BASE/key/'castclock.csv'
        if not p.exists():measure(key)
        for row in csv.DictReader(open(p)):
            out.append(dict(k=tag(row['tech']),dt=float(row['dt']),dist=float(row['dist']),
                          old=float(row['eta']),ratio=float(row['ratio']),match=row['match']))
    return out
def coeff(examples,speed,prior,edge):
    y=np.asarray([r['dt'] for r in examples])
    d=np.asarray([r['dist'] for r in examples])
    if not len(y):return [prior,edge,speed]
    goals=[]
    for rad in ([0] if not speed else list(range(0,405,5))):
        flight=np.maximum(0,d-rad)/speed if speed else np.zeros_like(d)
        b=np.clip(np.median(np.append(y-flight,np.full(5,prior))),max(8/30,prior-.15),prior+.2)
        loss=np.abs(y-flight-b).sum()+2.3*abs(b-prior)+.0012*abs(rad-edge)
        goals.append((float(loss),round(float(b),4),int(rad)))
    _,b,r=min(goals)
    return [b,r,speed]
def evaluate(meta,data):
    output=[]
    for k in ['all',*ANCHORS]:
        subset=[r for r in data if k=='all' or r['k']==k]
        if not subset:continue
        raw=[]
        for r in subset:
            b,edge,speed=meta['time'][r['k']]
            y=b+(max(0,r['dist']-edge)/speed if speed else 0)
            raw.append([r['old']-r['dt'],y-r['dt']])
        raw=np.asarray(raw)
        row=dict(spell=k,n=len(subset))
        for i,label in enumerate(['prior','corrected']):
            row[label+'_bias']=round(float(np.median(raw[:,i])),4)
            row[label+'_mae']=round(float(np.mean(np.abs(raw[:,i]))),4)
        output.append(row)
    return output
def learn(train,save='empirical1'):
    a=load(train)
    table={}
    for k,prior in ANCHORS.items():
        q=[r for r in a if r['k']==k]
        table[k]=coeff(q,*prior)
    f=[r['ratio'] for r in a if r['k']=='fist' and .15<r['ratio']<1.8]
    meta=dict(fit=train,records=len(a),time=table,fist=round(float(median(f+[1.] * 4)),4))
    freeze(HERE/'analysis'/(save+'.json'),dumps(meta))
    print(meta)
    return meta
def validate(name,check):
    meta=json.loads((HERE/'analysis'/(name+'.json')).read_bytes())
    assert not set(meta['fit'])&set(check)
    found=evaluate(meta,load(check))
    write_csv(HERE/'analysis'/(name+'_test_'+'_'.join(check)+'.csv'),found)
    for x in found:print(*x.values())
def export(parent,child,name='empirical1'):
    meta=json.loads((HERE/'analysis'/(name+'.json')).read_bytes())
    root=HERE/'policies'
    s=(root/(parent+'.lua')).read_text()
    def replace(x,y):
        nonlocal s
        assert s.count(x)==1,x
        s=s.replace(x,y)
    s='local travelFit='+lua(meta['time'])+'\nlocal slashRate='+str(meta['fist'])+'\n'+s
    replace('local dt=delay+warmup+distance/flight',"""local fit=travelFit[shape] or travelFit.raze
                        local dt=fit[1]+(cfg.castLag or 0)
                        if fit[3]>0 then dt=dt+max(0,v.d-fit[2])/fit[3] end
                        dt=max(delay,dt)""")
    replace('local dmg=power*(cfg.spellScale or 1.0)',"""local dmg=power*(cfg.spellScale or 1.0)
                        if shape=='fist' then
                           dmg=v.u:GetActualIncomingDamage(damage+(cfg.axe or 0)*8,DAMAGE_TYPE_PHYSICAL)*(cfg.fist or slashRate)
                        end""")
    replace('local dmg=damage*(cfg.fist or .72)','local dmg=damage*(cfg.fist or slashRate)')
    replace('dmg=dmg*.87^earlier','dmg=dmg*.85^earlier')
    freeze(root/(child+'.lua'),s)
if __name__=='__main__':
    if sys.argv[1]=='fit':learn(sys.argv[2:])
    elif sys.argv[1]=='test':validate('empirical1',sys.argv[2:])
    elif sys.argv[1]=='policy':export(*sys.argv[2:])
