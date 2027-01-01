"""Physical movement over the same 32-tick windows, per player. The action
vocabulary and frequency differ between replay extraction and the bot, so compare
position changes rather than clicks. Never feed future positions to a policy."""
from positions import *
from arena import BASE,BOTS
from profile5 import rows,events
from score import write_csv
from statistics import mean,median
from collections import defaultdict
from math import hypot
import sys
STEP=32/30
def describe(data):
    # key is the four-tick observation index. Skip gaps, long jumps, dead or off-lane heroes.
    velocity={};cursor=[]
    for tick,(x,y,live,contact,life) in sorted(data.items()):
        if not live or hypot(x,y)>=2100 or not contact:continue
        cursor.append((x,y,life))
        if tick-8 not in data:continue
        bx,by,before,near,_=data[tick-8]
        if not before or not near or hypot(bx,by)>=2100:continue
        a,b=x-bx,y-by
        if hypot(a,b)>555:continue
        velocity[tick]=((a+b)/math.sqrt(2)/STEP,(a-b)/math.sqrt(2)/STEP)
    if len(velocity)<18:return None
    turns=[];static=[]
    for t,(x,y) in velocity.items():
        if t-8 not in velocity:continue
        a,b=velocity[t-8]
        prev=hypot(a,b);now=hypot(x,y)
        if min(prev,now)>65:turns.append((a*x+b*y)/(prev*now)<-.342)
        static.append(max(prev,now)<42)
    if not static:return None
    avg=lambda v:round(mean(v),3)
    return dict(windows=len(velocity),seconds=round(STEP*len(velocity),2),in_lane=round(STEP*len(cursor),2),
        speed=avg(hypot(x,y) for x,y in velocity.values()),lateral=avg(abs(y) for x,y in velocity.values()),
        forward=avg(abs(x) for x,y in velocity.values()),slow=avg(hypot(x,y)<42 for x,y in velocity.values()),
        stationary=avg(static),reversal=avg(turns) if turns else 0,turnable=len(turns),
        center=avg(hypot(x,y) for x,y,hp in cursor),health=avg(hp for x,y,hp in cursor))
def professional():
    players=defaultdict(dict)
    actual={(r['match_id'],r['team']):r for r in csv.DictReader(open(HERE/'analysis/pro.csv')) if r['hero'] in BOTS}
    for r in csv.DictReader(open(HERE/'analysis/positions.csv')):
        key=r['match_id'],r['team']
        if key in actual:players[key[0]][int(r['pid'])]=actual[key]
    assert sum(map(len,players.values()))==91
    hashes={r['match_id']:r['samples_sha256'] for r in csv.DictReader(open(corpus/'matches.csv',encoding='utf-8-sig'))}
    for k,heroes in players.items():
        f='pro-'+k+'.jsonl.gz'
        raw=(scratch/f).read_bytes() if (scratch/f).exists() else zipfile.ZipFile(HERE.parent/'lane-bc-742-data.zip').read('lane-bc-742/data/'+f)
        assert hashlib.sha256(raw).hexdigest()==hashes[k]
        keys=tuple(('{"player":%d,'%p).encode() for p in heroes)
        data=defaultdict(dict)
        for line in gzip.decompress(raw).splitlines():
            if not line.startswith(keys):continue
            d=json.loads(line)
            if not 30<=d['t']<150:continue
            p=d['player'];tick=round(d['t']*7.5)
            if tick%8:continue
            assert d['hero'].replace('_','')==heroes[p]['hero'].replace('_','')
            assert tick not in data[p]
            # Apply the same 1,300-unit visibility cutoff as the 7031 controller.
            near=any(u[5]<=1300 for u in d['units'])
            data[p][tick]=(*d['xy'],d['hp']>0,near,d['hp']/max(1,d['maxhp']))
        for p,v in heroes.items():
            q=describe(data[p])
            if q:yield dict(match=k,seat=p,hero=v['hero'],policy='pro',lh3=int(v['lh3']),lh=int(v['lh5']),**q)
def controlled(tag):
    for r,d in events(rows(tag)):
        p=r['seat']
        g={int(q[0]):(float(q[5]),float(q[6]),float(q[1])>0,int(q[2])>0,float(q[1]))
            for q in d[p,'CS_L'] if 30<=int(q[0])/7.5<150}
        q=describe(g)
        if q:yield dict(match=r['match'],seat=p,hero=r['hero'],policy=r['policy'],lh3=r['lh3'],lh=r['lh'],**q)
def report(label):
    if label=='pro':
        file=HERE/'analysis/rhythm_pro.csv';g=list(professional())
    else:
        file=BASE/label/'rhythm.csv';g=list(controlled(label))
    assert g
    write_csv(file,g)
    s=[]
    for key in sorted(set(r['policy'] for r in g)):
        for h in ['all',*BOTS]:
            a=[r for r in g if r['policy']==key and (h=='all' or r['hero']==h)]
            if not a:continue
            y=dict(label=label,policy=key,hero=h,n=len(a),**{k:round(median(r[k] for r in a),3) for k in
               ('speed','forward','lateral','stationary','reversal','slow','windows','health','lh3','lh','center')})
            s.append(y)
            if h in ('all','puck','dragon_knight','void_spirit'):print(*(y[k] for k in list(y)[:11]))
    write_csv(file.with_name(file.stem+'_groups.csv'),s)
    return s
if __name__=='__main__':
    for tag in sys.argv[1:]:report(tag)
