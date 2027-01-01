"""Compare target proximity to pro frames. Bot measurements cover actionable decisions only."""
from profile5 import *
from score import read
from math import sqrt
import csv
def geometry(label):
    buckets=co.defaultdict(list)
    for row,d in events(rows(label)):
        side=row['seat'];s=1 if side==0 else -1
        for rec in d[side,'V5_GEOM']:
            step,near,h,dist,r,dx,dy,hp=map(float,rec)
            typ='melee' if r<=350 else 'archer'
            band=0 if h<=80 else 1 if h<=145 else 2 if h<=245 else 3
            buckets[row['policy'],typ,band].append((near,dist,r,dist-r,s*(dx+dy)/sqrt(2),abs(dx-dy)/sqrt(2),int(dist<=r+80),hp))
    ref={(r['typ'],int(r['band'])):r for r in csv.DictReader(open(HERE/'analysis/footwork.csv')) if r['health']=='all'}
    out=[]
    for (policy,typ,band),data in sorted(buckets.items()):
        item=dict(policy=policy,typ=typ,band=band,frames=len(data))
        cols=list(zip(*data))
        for i,key in enumerate(['nearest50','target50','range50','gap50','behind50','lateral50','reachable','heroHp']):
            item[key]=round((st.mean if i>5 else st.median)(cols[i]),4)
            item['pro_'+key]=float(ref[typ,band][key])
        out.append(item)
    if out:write_csv(BASE/label/'geometry.csv',out)
    return out
if __name__=='__main__':
    for label in sys.argv[1:]:
        print(label,'policy class band n dist proDist reach proReach')
        for x in geometry(label):
            print(*[x[k] for k in ['policy','typ','band','frames','target50','pro_target50','reachable','pro_reachable']])
