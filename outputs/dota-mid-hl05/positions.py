"""Derive mid-lane assignments from local, verified, pre-existing observations. No network."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import gzip,csv,hashlib,json,collections,math,zipfile
from statistics import median
HERE=Path(__file__).resolve().parent
corpus=HERE.parent/'lane-bc-742'
scratch=HERE.parents[1]/'work/scratch/patch742/data'
def job(r):
    k=r['match_id']
    if r['status']!='trained':return []
    f='pro-'+k+'.jsonl.gz'
    raw=(scratch/f).read_bytes() if (scratch/f).exists() else zipfile.ZipFile(HERE.parent/'lane-bc-742-data.zip').read('lane-bc-742/data/'+f)
    assert hashlib.sha256(raw).hexdigest()==r['samples_sha256']
    lanes=collections.defaultdict(list)
    for line in gzip.decompress(raw).splitlines():
        d=json.loads(line)
        lanes[d['player']].append(d)
    out=[]
    for team in (2,3):
        scored=[]
        for pid,obs in lanes.items():
            if obs[0]['team']!=team:continue
            q=[a for a in obs if 30<=a['t']<150]
            mid=[a for a in q if math.hypot(*a['xy'])<2100]
            close=[a for a in mid if a['units']]
            if not mid:continue
            scored.append((len(mid),pid,mid,close,obs))
        if not scored:continue
        scored.sort(reverse=True)
        n,pid,mid,close,obs=scored[0]
        second=scored[1][0] if len(scored)>1 else 0
        o=obs[-1]
        near=[min(u[5] for u in a['units']) for a in close]
        atk=[a for a in mid if a['kind']=='attack']
        out.append(dict(match_id=k,league=r['league'],team=team,pid=pid,hero=o['hero'],mid_seconds=round(n*4/30,3),
            runner_up=round(second*4/30,3),near_creeps=round(len(close)*4/30,3),
            credible=int(n>=450 and n-second>=120),last_time=o['t'],lh3=o['hits'],move=sum(x['kind']=='move' for x in mid),
            attacks=len(atk),wait=sum(x['kind']=='wait' for x in mid),
            median_distance=int(median(near)) if near else None,range=o['range'],early_damage=median(a['damage'] for a in mid if a['t']<=mid[0]['t']+10),
            hp_pct=round(100*median(a['hp']/max(1,a['maxhp']) for a in mid),2)))
    return out
if __name__=='__main__':
    source=list(csv.DictReader(open(corpus/'matches.csv',encoding='utf-8-sig')))
    with ProcessPoolExecutor(3) as pool:rows=[r for g in pool.map(job,source,chunksize=6) for r in g]
    with (HERE/'analysis/positions.csv').open('w') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    print('teams',len(rows),'confident',sum(x['credible'] for x in rows))
