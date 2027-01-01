"""Independent post-game checks for the private 1v1. Input is an immutable event stream."""
from arena6 import *
from collections import Counter
import statistics as st
NAMES=dict(zip(BOTS,['风行者','紫猫','影魔','帕克','火猫','龙骑士']))
assert list(NAMES)==['windrunner','void_spirit','nevermore','puck','ember_spirit','dragon_knight']
def inspect(log,row):
    p=row['seat'];d=lambda key:log[p,key]
    t0=float(d('A_START')[0][0])
    end=t0+float(d('LANE_END')[0][2])+.001
    checks={}
    cs=sum(float(q[0])<=end and int(q[2])!=2+p for q in d('OB_END'))
    dn=sum(float(q[0])<=end and int(q[2])==2+p for q in d('OB_END'))
    assert cs==row['verified_lh'] and row['min_delay']>=266.50
    checks.update(match=row['match'],seat=p,seed=row['seed'],hero=row['hero'],opponent=row['opponent'],
        policy=row['policy'],lh=cs,deny=dn,engine_lh=row['engine_lh'],gold=row['gold'],xp=row['xp'],
        kills=row['kills'],deaths=row['deaths'],min_delay=row['min_delay'],lane_sec=row['lane_sec'])
    # Each checkout needs both a matching purchase event and a successful gold transaction.
    paid={}
    for sent,at,ok,item,price,before,after in d('A_BUILD'):
        if not item.startswith('item_') or ok!='1':continue
        assert float(at)-float(sent)>=.26649
        assert int(before)-int(after)==int(price) and (int(price)>0 or item=='item_ward_observer')
        assert any(name==item and abs(float(time)-float(at)-t0)<.11 for time,name in d('OB_BUY')),(row['match'],p,item)
        assert item not in paid
        paid[item]=(float(at),int(price))
    checks.update(shop_gold=sum(price for _,price in paid.values()),
        ship_calls=sum(q[3]=='true' for q in d('V5_SHIP')),
        bottle_uses=sum(q[1]=='item_bottle' for q in d('OB_CAST')))
    for short in ['ward_observer','ward_sentry','bottle','boots','gloves']:
        item='item_'+short
        checks['paid_'+short]=int(item in paid)
        if short.startswith('ward'):continue
        found=[float(q[0]) for q in d('V5_GOODS') if len(q)>6 and
               any(slot.split('=')[0] in list('012345') and slot.split('=')[1].split('/')[0]==item
                   for slot in q[6].split(',') if '=' in slot)]
        if found:assert item in paid and min(found)>=paid[item][0]-.005
        checks[short+'_bought_s']=round(paid[item][0],3) if item in paid else ''
        checks[short+'_bag_s']=min(found) if found else ''
        checks[short+'_bag']=int(bool(found))
    plants=Counter()
    for time,kind,uid,x,y in d('OB_PLANT'):
        assert 'item_ward_'+kind in paid and (float(x)**2+float(y)**2)>40**2
        assert any(a.startswith('item_ward_') and abs(float(s)-float(time))<.12 for s,a in d('OB_CAST'))
        plants[kind]+=1
    removed=Counter()
    for time,kind,uid,other in d('OB_REMOVE'):
        assert int(other)==1-p
        placed=[s for s,k,e,*xy in log[1-p,'OB_PLANT'] if e==uid and k==kind and float(s)<=float(time)]
        assert placed and any(e==uid and float(placed[-1])<=float(s)<=float(time) for s,e in d('OB_WARD_ORDER'))
        if float(time)<=end:removed[kind]+=1
    checks.update(obs=plants['observer'],sentry=plants['sentry'],deward_obs=removed['observer'],
        deward_sentry=removed['sentry'],deward_both=sum(removed.values()),deward_any=int(bool(removed)),
        remaining_lh_delta=checks['engine_lh']-cs-sum(removed.values()))
    assert sum(removed.values())==row['ward_lh']
    # Only the engine's water activation counts. A bottle can delay the activation.
    water=[float(q[0]) for q in d('OB_GRAB') if q[1]=='7' and 120<=float(q[0])<=end]
    orders=[(float(t),int(float(x)>0)) for t,e,x,y in d('OB_RUNE_ORDER')]
    tasks=d('V5_TASK')
    for t,bank in orders:
        assert any(k=='grab' and int(float(a))==bank and .25<t-int(step)/7.5-row['origin']<.45
                   for step,k,a,b in tasks),(row['match'],p,t,bank)
    assert all(any(t<=u+.005 for t,b in orders) for u in water)
    checks.update(water=len(water),water_any=int(bool(water)),water_times='|'.join('%.2f'%u for u in water),
        go_river=sum(q[1]=='river' for q in tasks),rune_orders=len(orders),nw_orders=sum(b==0 for t,b in orders),
        se_orders=sum(b==1 for t,b in orders),fixed_orders=len(d('OB_REDIRECT')))
    modes=Counter(q[1] for q in d('V5_PLAN'))
    estimates={tuple(a[2:]) for a in d('V5_PLAN')}
    assert len(estimates)>1 if row['policy'].startswith('net') else len(estimates)==1
    for key in ['lane','press','guard']:checks[key]=modes[key]
    checks.update(cover=sum(q[1]=='cover' for q in tasks),forecasts=sum(modes.values()),aborted_raze=len(d('V5_ABORT')))
    for i in [1,2,3]:
        spell='nevermore_shadowraze'+str(i)
        casts=[float(t) for t,s in d('OB_CAST') if s==spell]
        hits=[float(q[0]) for q in d('OB_SPELL') if q[-1]==spell and float(q[4])>0]
        checks['raze'+str(i)]=len(casts)
        checks['hit'+str(i)]=sum(any(abs(t-h)<.04 for h in hits) for t in casts)
    return checks


def audit(tag,partial=False):
    root=HERE/'results'/tag
    spec=json.loads((root/'schedule.json').read_text())
    assert sha((root/'policy.lua').read_bytes())==spec['policy']
    files=sorted(root.glob(tag+'-*.gz'))
    if not partial:assert len(files)==len(spec['cases'])
    rows=[]
    for f in files:
        i=int(f.stem.rsplit('-',1)[1])
        case=dict(spec['cases'][i],match=f.stem)
        m=json.loads(f.with_suffix('.json').read_text())
        assert not m['failures'] and sha(f.read_bytes())==m['event_hash']
        raw=gzip.decompress(f.read_bytes())
        rawrows,reasons=lanescore(raw,case)
        assert not reasons and m['rows']==rawrows,(f,reasons)
        data=score.events(raw)
        for row in rawrows:rows.append(inspect(data,row))
    if not partial:
        score.write_csv(root/'audit.csv',rows)
    return rows
def groups(rows):
    return [(NAMES[h],[r for r in rows if r['hero']==h]) for h in BOTS]+[('合计',rows)]
def total(rows,k):return sum(r[k] for r in rows)
def avg(rows,k):return total(rows,k)/len(rows)
if __name__=='__main__':
    data=audit(sys.argv[1],'partial' in sys.argv)
    columns='paid_bottle bottle_bag paid_boots boots_bag water_any water obs sentry deward_obs deward_sentry deward_any remaining_lh_delta'.split()
    print('hero n lh dn',*columns)
    for h,x in groups(data):
        if x:print(h,len(x),round(avg(x,'lh'),2),round(avg(x,'deny'),2),*[total(x,k) for k in columns])
