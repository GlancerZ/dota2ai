"""Analyze balanced two-actor tests, keeping each pair/side swap block together."""
from arena import *
from profile5 import rows
from score import read
import numpy as np
import csv
METRICS=['lh','deny','lh3','gold','xp','deaths','kills','low_pct','health','opp_lh','netgold','netxp','value','hurt1','hurt2','hurt3']
def ensure(r):
    if 'initial_gold' in r:return r['initial_gold']==600 and r['first_order_gold']==600
    s=gzip.decompress((BASE/r['label']/(r['match']+'.gz')).read_bytes()).splitlines()
    status=next(v.split() for v in s if v.startswith(f"A_STATUS {r['seat']} 0 ".encode()))
    request=next(v.split() for v in s if v.startswith(f"A_BUILD {r['seat']} ".encode()))
    return status[11]==request[-2]==b'600'
def complete(a,strict=True):
    flags=set((r['label'],r['block']) for r in a if strict and not ensure(r))
    return [r for r in a if (r['label'],r['block']) not in flags],flags
def compare(a,A,B,group='all',bootstrap=5000):
    if not a:return []
    assert A!=B
    blocks=co.defaultdict(list)
    for r in a:
        if r['policy'] in (A,B):
            blocks[r['label'],r['block']].append(r)
    v=[]
    for key,items in blocks.items():
        q=[]
        for p in (A,B):
            subset=[r for r in items if r['policy']==p]
            assert subset and len(subset)*2==len(items),(key,A,B,len(subset),len(items))
            q.append([[r[k] for k in METRICS] for r in subset])
        v.append(q)
    v=np.array(v,dtype=float)
    b=v.mean(2)
    indices=np.random.default_rng(216090).integers(0,len(b),size=(bootstrap,len(b)))
    intervals=np.quantile((b[:,0]-b[:,1])[indices].mean(axis=1),[.025,.975],axis=0)
    m=b.mean(0)
    return [dict(group=group,left=A,right=B,n=sum(1 for r in a if r['policy']==A),blocks=len(b),metric=k,
           a=round(float(m[0,j]),4),b=round(float(m[1,j]),4),diff=round(float(m[0,j]-m[1,j]),4),
           lo=round(float(intervals[0,j]),4),hi=round(float(intervals[1,j]),4))
           for j,k in enumerate(METRICS)]
def tournament(label,keep=True):
    a,flags=complete(rows(label),strict=keep)
    case=json.loads((BASE/label/'plan.json').read_text())['cases'][0]
    A,B=[x['policy'] for x in case['sides']]
    output=compare(a,A,B)
    if any(r['policy'] in NET for r in a):return output
    for hero in BOTS:output.extend(compare([r for r in a if r['hero']==hero],A,B,hero))
    if keep:write_csv(BASE/label/'paired.csv',output)
    print(label,'missing blocks',sorted(flags),'diff using first-listed policy',A,'over',B)
    for r in output:
        if r['group']=='all' and r['metric'] in ['lh','deny','xp','gold','deaths','value']:
            print(r['metric'],r['a'],r['b'],r['diff'],r['lo'],r['hi'])
    return output
if __name__=='__main__':
    for name in sys.argv[1:]:tournament(name)
