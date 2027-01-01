from base7 import *
def pairs(mode,base,start):
    order=[0,1,2,3,4,5]
    rounds=[]
    for j in range(5):
        rounds.append([(order[i],order[-1-i]) for i in range(3)])
        order=order[:1]+order[-1:]+order[1:-1]
    assert len({tuple(sorted(p)) for w in rounds for p in w})==15
    jobs=[]
    if mode=='train':waves=4
    elif mode=='probe':waves=1
    elif mode in ('full','dual'):waves=5
    elif mode in ('quick','test'):waves=2
    else:raise ValueError(mode)
    for w in range(waves):
        for u,v in rounds[(w+start)%5]:
            for i,j in [(u,v),(v,u)]:
                paired=mode in ('dual','test')
                block=len(jobs)//(2 if paired else 1)
                for m in range(2 if paired else 1):
                    a,b=('new','new') if not paired else (('new','old') if m==0 else ('old','new'))
                    jobs.append(fixture(BOTS[i],BOTS[j],a+'0',b+'1',base+block,block,300))
    return jobs
def build(model):
    weights=json.loads((models/(model+'.json')).read_text())
    actors={}
    for bank in (0,1):
        for key in ['new','old']:
            a=hl.actor(True,bank);a['config']['options']=key=='new'
            actors[key+str(bank)]=a
    hl.dkbridge()
    prog=policy(weights)
    h,s=lib.common_header(*fixture(BOTS[0],BOTS[-1],'new0','old1',1)['sides'],actors,prog)
    lib.validate(hl.player(),hl.laboratory(),h,s)
    return weights,actors,prog
def run(tag,model,mode,base,start='0',parallel='6'):
    assert all(lib.re.fullmatch('[a-z][a-z0-9_]{1,28}',k) for k in (tag,model))
    cases=pairs(mode,int(base),int(start))
    n=min(len(cases),int(parallel))
    assert 1<=n<=8
    weights,actors,prog=build(model)
    begin=time.monotonic()
    out=store/tag
    with lib.active(n):
        hl.deploy(n,'hl7'+tag)
        out.mkdir(parents=True,exist_ok=True)
        freeze(out/'policy.lua',prog)
        spec=dict(actors=actors,cases=cases,model=model,mode=mode,weights=sha(dumps(weights).encode()),policy=sha(prog.encode()),
          shop=sha(hl.player().encode()),lab=sha(hl.laboratory().encode()),observer=sha(hl.observer().encode()),
          files={k:sha((HERE/k).read_bytes()) for k in ['base7.py','options.lua','run7.py']})
        freeze(out/'schedule.json',dumps(spec))
        q=queue.Queue()
        for i,g in enumerate(cases):
            key=f'{tag}-{i:04}'
            if not (out/(key+'.json')).exists():q.put((key,g))
        def worker(j):
            while True:
                try:key,case=q.get_nowait()
                except queue.Empty:return
                game=dict(case,match=key)
                for trial in range(3):
                    raw,wall=lib.play(j,game,actors,prog,key)
                    rows,issues=lib.lanescore(raw,game)
                    log=score.events(raw)
                    decisions=[len(log[p,'V5_CHOICE']) for p in (0,1)]
                    assert all((k>0)==r['policy'].startswith('new') for k,r in zip(decisions,rows)),(key,decisions)
                    data=gzip.compress(raw,compresslevel=2,mtime=0)
                    dest=out if not issues else out/'invalid'/str(trial)
                    dest.mkdir(exist_ok=True,parents=True)
                    (dest/(key+'.gz')).write_bytes(data)
                    (dest/(key+'.json')).write_text(dumps(dict(event_hash=sha(data),rows=rows,failures=issues,wall=wall)))
                    for ext in ['.con','.log']:(TEMP/(key+ext)).unlink(missing_ok=True)
                    print(key,round(wall,1),issues,decisions,[r['verified_lh'] for r in rows],raw.count(b'OB_GRAB '),flush=True)
                    if not issues:break
                else:raise RuntimeError('Rejected repeatedly '+key)
        with ThreadPoolExecutor(n) as pool:list(pool.map(worker,range(n)))
        rows=[r for f in sorted(out.glob(tag+'-*.json')) for r in json.loads(f.read_text())['rows']]
        assert len(rows)==len(cases)*2
        score.write_csv(out/'scores.csv',rows)
        print('complete',tag,len(cases),round(time.monotonic()-begin,2))
if __name__=='__main__':run(*sys.argv[1:])
