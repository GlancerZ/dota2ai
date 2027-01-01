"""Check per-team ward and water counts. Never equate requested orders with pickups."""
from base7 import *
from collections import Counter
def historical():
    result=[]
    for tag in ('roll01','roll02','roll03','versus06','versus_init'):
        for f in sorted((store/tag).glob(tag+'-*.gz')):
            log=score.read(f)
            named=[]
            for p in (0,1):
                placed=Counter(s[1] for s in log[p,'OB_PLANT'])
                initial=[(float(t),item) for t,item in log[p,'OB_BUY'] if item.startswith('item_ward_')]
                assert Counter(x[1] for x in initial)=={'item_ward_observer':1,'item_ward_sentry':1}
                assert placed==dict(observer=1,sentry=1)
                assert all(0<=x[0]<5 for x in initial)
                named.extend(float(t) for t,kind in log[p,'OB_GRAB'] if kind=='7')
            assert len(named)<=4 and all(t>=120 for t in named)
            assert len(log[-1,'OB_RESET'])==2
            for t in [120,240]:
                entities={'nw':set(),'se':set()}
                for s,e,x,y,*_ in log[-1,'OB_RIVER']+log[0,'OB_RUNE_ORDER']+log[1,'OB_RUNE_ORDER']:
                    if not t<=float(s)<t+14.5:continue
                    for bank,xx,yy in [('nw',-1640,1112),('se',1180,-1216)]:
                        if (float(x)-xx)**2+(float(y)-yy)**2<140**2:entities[bank].add(e)
                result.append(dict(tag=tag,match=f.stem,cycle=t,nw=len(entities['nw']),se=len(entities['se']),
                    activated=sum(t<=z<t+60.1 for z in named)))
    assert len(result)==312
    score.write_csv(HERE/'validation/rune_counts.csv',result)
    return result
def validation():
    data=[score.read(HERE/'validation/limits01'/f'limits01-{i:04}.gz') for i in range(3)]
    for i,log in enumerate(data):
        n=0 if i else 1
        expected=[(1,1,2),(1,1,2),(n,n,2),(n,n,2),(1+n,1+n,2)]
        samples=[tuple(map(int,r[1:])) for r in log[-1,'OB_TOTAL']]
        assert samples[:5]==expected
        if i<2:
            assert samples[7]==samples[4] and samples[9]==(1+n,1+n,4)
            def ids(t):return {int(q[2]) for q in log[-1,'OB_SAMPLE'] if abs(float(q[0])-t)<.32 and q[1] in ('nw','se')}
            assert len(ids(120.23)-ids(0.26))==2 and len(ids(240.20)-ids(120.23))==2
            assert len(log[-1,'OB_EXPIRE'])==2
            for name,idx,placed,end,life in log[-1,'OB_EXPIRE']:
                assert abs(float(life)-(360 if name=='npc_dota_observer_wards' else 420))<.1
    return True
if __name__=='__main__':
    a=historical()
    print(Counter((r['nw'],r['se']) for r in a),Counter(r['activated'] for r in a))
    print('New entity IDs / lifetimes',validation())


def verify_quota_room():
    count=0
    files=sorted((store/'rulecheck').glob('rulecheck-*.gz'))
    assert len(files)==6
    for f in files:
        d=score.read(f)
        assert not d[-1,'OB_RESET']
        seen=d[-1,'OB_TOTAL']
        assert [r[1:] for r in (seen[0],seen[2],seen[4],seen[9])]==[['1','1','2'],['1','1','2'],['2','2','2'],['2','2','4']]
        for p in (0,1):
            assert [s[1:] for s in d[p,'V5_STOCK']]==[['item_ward_observer','1'],['item_ward_sentry','2']]
            count+=len(d[p,'OB_GRAB'])
            assert all(r[1]=='7' for r in d[p,'OB_GRAB'])
    print('Preserved opening bounties / constrained stock',len(files),count)
if __name__=='__main__':verify_quota_room()
