"""Versioned private matches. A trial owns the local slots until its jobs have exited."""
import sys,re,os,time,gzip,json,shutil,hashlib,threading,fcntl,itertools,random,collections as co
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from engine import HERE,H,C,play
from score import events,score,write_csv,sha,compact
from roster import BOTS,ORIGINAL
BASE=HERE/'results'
NET={'lane40','lane50'}
def dumps(d):return json.dumps(d,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
def freeze(path,text):
    if path.exists():
        if path.read_text()!=text:raise RuntimeError('Input changed '+str(path))
    else:path.write_text(text)
def lua(a):
    if isinstance(a,bool):return str(a).lower()
    if isinstance(a,dict):return '{'+','.join('['+lua(k)+']='+lua(v) for k,v in a.items())+'}'
    if isinstance(a,(tuple,list)):return '{'+','.join(map(lua,a))+'}'
    if isinstance(a,str):
        assert re.fullmatch('[A-Za-z0-9_.:-]+',a)
        return '"'+a+'"'
    if a is None:return 'nil'
    if type(a) not in (int,float) or abs(a)>1e12:raise ValueError(a)
    return str(a)
def scheme(src='hl03',cfg=None,heroes=None):
    return dict(source=src,config=cfg or {},heroes=heroes or {})
def roster(**kw):
    a={k:scheme(k) for k in ['hl03','hl04','lane40','lane50']}
    a.update(kw);return a
def side(hero,policy):
    return dict(hero=hero,policy=policy,actor=(policy if policy in NET else 'hl3'))
def fixture(ha,hb,a,b,seed,block=0,seconds=300):
    assert ha!=hb and ha in BOTS and hb in BOTS
    assert all(p not in NET or h in ORIGINAL for p,h in [(a,ha),(b,hb)])
    return dict(seed=seed,sides=[side(ha,a),side(hb,b)],block=block,duration=seconds)
def circle(a,b,base,rounds=1,rot=0,seconds=300):
    """All heroes twice on each side for each policy per ring; no mirror or missing opponents."""
    cycles=[(0,1,2,3,4,5),(0,2,4,1,5,3),(0,4,1,3,5,2),(0,5,2,4,3,1),(0,3,1,5,2,4)]
    for r in range(rounds):
        arr=cycles[(rot+r)%len(cycles)]
        for j,k in enumerate(arr):
            for q,(u,v) in enumerate([(BOTS[k],BOTS[arr[(j+1)%6]]),(BOTS[arr[(j+1)%6]],BOTS[k])]):
                for seat,(m,n) in enumerate([(a,b),(b,a)]):
                    yield fixture(u,v,m,n,base+100*r+j*4+2*q+seat,r*6+j,seconds)
def allpairs(a,b,base,rounds=1,seconds=300):
    for r in range(rounds):
        for j,(x,y) in enumerate(itertools.combinations(BOTS,2)):
            for q,(u,v) in enumerate([(x,y),(y,x)]):
                for seat,(m,n) in enumerate([(a,b),(b,a)]):
                    yield fixture(u,v,m,n,base+r*100+4*j+2*q+seat,15*r+j,seconds)
def fixed(a,b,base,rounds=1,seconds=300):
    assert b in NET
    for r in range(rounds):
        for j,x in enumerate(BOTS):
            for m in [0,1]:
                y=ORIGINAL[m] if x not in ORIGINAL else ORIGINAL[1-j]
                seed=base+r*10000+101*j+457*m
                yield fixture(x,y,a,b,seed,r*12+j*2+m,seconds)
                yield fixture(y,x,b,a,seed,r*12+j*2+m,seconds)
def assign(cfg,hero):
    return dict(cfg['config'],**cfg['heroes'].get(hero,{}))
def compose(a,b,configs,sources):
    players=[a,b]
    values=[configs[r['policy']] for r in players]
    profile={p:assign(v,players[p]['hero']) for p,v in enumerate(values)}
    header='local PROFILE='+lua(profile)+'\nlocal MATRIX={}\nlocal EXPLORE=false\n'
    names=[v['source'] for v in values]
    code='local seats={}\n'
    for p,n in enumerate(names):
        if n in NET:continue
        code+='do\n'+sources[n]+'\nseats['+str(p)+']=decide\nend\n'
    code+='local function decide(mode,bot,name,id,...) return seats[id](mode,bot,name,id,...) end\n'
    return header,code
def configuration(name):
    assert re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,36}',name)
    return (HERE/'policies'/(name+'.lua')).read_text()
def snapshot(label,games,configs,speed):
    assert re.fullmatch('[a-z0-9_]{1,36}',label)
    folder=BASE/label;folder.mkdir(parents=True,exist_ok=True)
    used=sorted(set(r['policy'] for c in games for r in c['sides']))
    configs={p:configs[p] for p in used}
    sources={k:configuration(k) for k in sorted(set(v['source'] for v in configs.values())-NET)}
    for k,src in sources.items():freeze(folder/(k+'.lua'),src)
    frozen=['engine.py','integrate.py','dragon.py','dragon.lua','observer.lua','roster.py','arena.py','score.py']
    inputs={k:sha((HERE/k).read_bytes()) for k in frozen}
    archive=HERE/'scripts'
    for k in frozen:
        p=archive/inputs[k][:12];p.mkdir(exist_ok=True)
        freeze(p/k,(HERE/k).read_text())
    lane_files=['player.lua','hero_selection.lua','lab.lua']
    lane_files += sorted({v['source']+'.lua' for v in configs.values() if v['source'] in NET})
    for f in [C/'config00.lua']+[C/'lane'/n for n in lane_files]:
        inputs[f.name]=sha(f.read_bytes())
    spec=dict(label=label,version=7031,inputs=inputs,speed=speed,configs=configs,
        sources={k:sha(src.encode()) for k,src in sources.items()},cases=games)
    freeze(folder/'plan.json',dumps(spec))
    return folder,configs,sources
badlua=rb'(?:Script Runtime Error|stack traceback:|MID_REJECT|LANE_WRONG_PICK|FATAL ERROR|Error running script|Script Compile Error|called on an entity|currently running bot|VScript error)[^\n]{0,210}'
keep=(b'A_STATUS ',b'A_HERO ',b'A_BUILD ',b'A_START ',b'A_LIMIT ',b'LANE_END ',b'A_GO ',b'CS_',b'HL_',b'OB_',b'V5_')
def playone(slot,spec,configs,sources,folder,speed,attempt):
    tag=spec['match'];a,b=spec['sides']
    header,program=compose(a,b,configs,sources)
    code,wall=play(slot,spec['seed'],a['hero'],b['hero'],a['actor'],b['actor'],horizon=spec['duration'],
        speed=speed,tag=tag,limit=max(100,int(spec['duration']*.36)),program=program,header=header)
    f=H/(tag+'.con')
    raw=f.read_bytes() if f.exists() else b''
    errs=re.findall(badlua,raw)
    if errs:raise RuntimeError((tag,errs[:2]))
    if raw.count(b'LANE_END ')!=2:
        raise RuntimeError((tag,wall,code,'No completed match',len(raw)))
    parts=(s.split(b'[VScript] ',1)[1] for s in raw.splitlines() if b'[VScript] ' in s)
    stream=b'\n'.join(s for s in parts if s.startswith(keep))+b'\n'
    assert b'OB_END ' in stream
    data=events(stream)
    rows,reasons=score(data,spec)
    packed=gzip.compress(stream,compresslevel=2,mtime=0)
    metadata=dict(match=tag,slot=slot,attempt=attempt,code=code,seconds=wall,failures=reasons,
        script_errors=0,source_hash=sha(raw),event_hash=sha(packed),rows=rows)
    dst=folder if not reasons else folder/'clock'/str(attempt)
    dst.mkdir(parents=True,exist_ok=True)
    (dst/(tag+'.gz')).write_bytes(packed)
    (dst/(tag+'.json')).write_text(json.dumps(metadata)+'\n')
    for q in (f,f.with_suffix('.log')):q.unlink(missing_ok=True)
    return metadata
def readout(label,printout=True):
    folder=BASE/label
    spec=json.loads((folder/'plan.json').read_bytes())
    ls=sorted(folder.glob(label+'-*.json'))
    rows=[r for f in ls for r in json.loads(f.read_bytes())['rows']]
    if not rows:return []
    if len(ls)==len(spec['cases']):
        write_csv(folder/'scores.csv',rows)
        avg=[dict(policy=k,n=sum(r['policy']==k for r in rows),**compact([r for r in rows if r['policy']==k])) for k in spec['configs']]
        write_csv(folder/'summary.csv',avg)
    if printout:
        for pol in sorted(spec['configs']):
            sub=[r for r in rows if r['policy']==pol]
            print(label,pol,len(sub),compact(sub),flush=True)
    return rows
def run(label,games,configs,speed=16,slots=8):
    games=[dict(c,match=f'{label}-{i:04d}') for i,c in enumerate(games)]
    assert games and 0<len(games)<10000 and 0<slots<=8
    assert H.is_dir()
    from queue import Queue,Empty
    started=time.monotonic()
    with (H/'active').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        folder,configs,sources=snapshot(label,games,configs,speed)
        pending=Queue();stop=threading.Event();tally=[]
        for g in games:
            if not (folder/(g['match']+'.json')).exists():pending.put(g)
        def worker(slot):
            while not stop.is_set():
                try:g=pending.get_nowait()
                except Empty:return
                try:
                    tag=g['match'];start=len(list((folder/'clock').glob('*/'+tag+'.json')))
                    for i in range(start,start+5):
                        m=playone(slot,g,configs,sources,folder,speed,i)
                        if m['failures']:
                            print('retry',tag,slot,m['failures'],flush=True)
                            continue
                        tally.append(m['seconds'])
                        if len(tally)%24==0 or len(tally)==len(games):
                            print(label,'complete',len(tally),'of',len(games),'elapsed',int(time.monotonic()-started),'seconds',flush=True)
                        break
                    else:raise RuntimeError('repeated clock failures '+tag)
                except BaseException:
                    stop.set();raise
        with ThreadPoolExecutor(slots) as pool:list(pool.map(worker,range(slots)))
    rows=readout(label)
    assert len(rows)==2*len(games)
    return rows
if __name__=='__main__':
    for label in sys.argv[1:]:readout(label)
