from hybrid import *
import queue,time
def schedule(mode,seed,seconds):
    actors={('net' if v else 'fixed')+str(bank):actor(v,bank) for v in [False,True] for bank in (0,1)}
    if mode=='lane':
        # Keep the same shop, costs and network. Disable deliberate excursions & ward tasks.
        for a in actors.values():a['config'].update(vision=False,river=False)
    if mode=='check':pairs=[(0,1),(2,3),(4,5)]
    elif mode in ('ring','ab12'):pairs=[(0,1),(2,3),(4,5),(3,0),(1,4),(5,2)]
    elif mode in ('pairs','lane'):pairs=[(i,j) for i in range(6) for j in range(6) if i!=j]
    elif mode=='ab':pairs=[(i,j) for i in range(6) for j in range(6) if i!=j]
    else:raise ValueError(mode)
    games=[]
    for k,(i,j) in enumerate(pairs):
        for m in range(2 if mode.startswith('ab') else 1):
            a='net' if not m else 'fixed'
            b='fixed' if mode.startswith('ab') and not m else 'net'
            games.append(fixture(BOTS[i],BOTS[j],a+'0',b+'1',seed+k,k,seconds))
    return actors,games
def main(tag,mode,seed,seconds=300):
    assert re.fullmatch('[a-z][a-z0-9_]{1,28}',tag)
    actors,games=schedule(mode,int(seed),int(seconds))
    n=min(6,len(games));out=HERE/'results'/tag
    dkbridge()
    prog=policy()
    h,s=common_header(*games[0]['sides'],actors,prog)
    validate(player(),laboratory(),h,s)
    start=time.monotonic()
    with active(n):
        out.mkdir(parents=True,exist_ok=True)
        deploy(n,tag)
        freeze(out/'policy.lua',prog)
        files={z.name:sha(z.read_bytes()) for z in HERE.iterdir() if z.is_file() and z.suffix in ('.lua','.txt','.py','.json') and z.name not in ['audit6.py','report6.py']}
        spec=dict(actors=actors,cases=games,policy=sha(prog.encode()),shop=sha(player().encode()),lab=sha(laboratory().encode()),observer=sha(observer().encode()),files=files)
        freeze(out/'schedule.json',dumps(spec))
        pending=queue.Queue()
        for i,g in enumerate(games):
            key=f'{tag}-{i:04}'
            if not (out/(key+'.json')).exists():pending.put((key,g))
        def worker(j):
            while True:
                try:key,g=pending.get_nowait()
                except queue.Empty:return
                g=dict(g,match=key)
                for attempt in range(3):
                    stream,wall=play(j,g,actors,prog,key)
                    rows,reasons=lanescore(stream,g)
                    packed=gzip.compress(stream,compresslevel=2,mtime=0)
                    dest=out if not reasons else out/'invalid'/str(attempt)
                    dest.mkdir(parents=True,exist_ok=True)
                    (dest/(key+'.gz')).write_bytes(packed)
                    (dest/(key+'.json')).write_text(dumps(dict(event_hash=sha(packed),rows=rows,failures=reasons,wall=wall)))
                    for ext in ['.con','.log']:(TEMP/(key+ext)).unlink(missing_ok=True)
                    print(key,round(wall,2),reasons,[r['lh'] for r in rows],*[stream.count(s.encode()) for s in ['OB_PLANT ','OB_REMOVE ','OB_GRAB ','V5_ABORT ']],flush=True)
                    if not reasons:break
                else:raise RuntimeError('Timing validation repeatedly failed: '+key)
        with ThreadPoolExecutor(n) as pool:list(pool.map(worker,range(n)))
        rows=[r for f in sorted(out.glob(tag+'-*.json')) for r in json.loads(f.read_text())['rows']]
        assert len(rows)==len(games)*2
        score.write_csv(out/'scores.csv',rows);print(len(games),'complete',round(time.monotonic()-start,2))
if __name__=='__main__':main(*sys.argv[1:])
