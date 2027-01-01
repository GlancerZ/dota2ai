"""Each training batch consists of 40 home/away pairs. Validation is out of sample."""
from field8 import game,BOTS,lib,b,sub,program,hl
import itertools,math,random,collections
BATCH=80
ROUNDS=375
N=4
EVAL={math.ceil(i*ROUNDS/40) for i in range(1,41)}
PAIRS=list(itertools.combinations(range(6),2))
def cases(k,test=False):
    assert 1<=k<=ROUNDS
    if test:
        assert k in EVAL
        groups=[(i,j) for a,b0 in PAIRS for i,j in [(a,b0),(b0,a)]]
    else:
        groups=[PAIRS[i%15] for i in range((k-1)*32,k*32)]+[(i%6,i%6) for i in range((k-1)*8,k*8)]
        random.Random(320000+k).shuffle(groups)
    games=[]
    for q,(i,j) in enumerate(groups):
        for flip in (0,1):
            m=len(games)
            tag=('ev' if test else 'tr')+f'{k:04d}-{m:04d}'
            if test:
                a,v=('new0','old1') if flip==0 else ('old0','new1')
                # Same initial draw for a hero/seat in the two arms. Engine RNG remains live.
                case=game(i,j,350000000+k*100+q,q,600,a,v)
            else:
                case=game(*((i,j) if flip==0 else (j,i)),330000000+k*100+m,q)
            games.append(dict(case,match=tag))
    return games
def version(weights,actors,control=None):
    import copy
    actors=copy.deepcopy(actors)
    src=program(weights)
    if control is not None:
        src=sub(src,'    local weights='+b.lua(weights), '    local current='+b.lua(weights)+'\n    local initial='+b.lua(control))
        src=sub(src,'    local function infer(x,h)','    local function infer(x,h,cfg)\n        local weights=cfg.untrained and initial or current')
        src=sub(src,'        local p=infer(x,i)','        local p=infer(x,i,cfg)')
        for i in (0,1):actors['old'+str(i)]['config'].update(options=True,untrained=True)
    h,s=lib.common_header(*game(5,5,1,0,600,'new0','old1' if control else 'new1')['sides'],actors,src)
    lib.validate(hl.player(),hl.laboratory(),h,s)
    return src,actors
def check():
    counts=collections.Counter()
    seeds=set()
    for k in range(1,ROUNDS+1):
        chunk=cases(k)
        assert len(chunk)==BATCH
        for g in chunk:
            a,v=g['sides']
            counts[a['hero'],v['hero']]+=1
            seeds.add(g['seed'])
        if k in EVAL:
            e=cases(k,True)
            assert len(e)==60 and all(e[i]['seed']==e[i+1]['seed'] for i in range(0,60,2))
            assert all(sum(s['policy'].startswith('old') for s in g['sides'])==1 for g in e)
    assert len(seeds)==30000 and len(counts)==36 and len(EVAL)==40
    for (i,j),n in counts.items():assert n==(1000 if i==j else 800)
    return dict(official=30000,evaluation=2400,updates=ROUNDS,mirror=6000,minutes=10)
if __name__=='__main__':print(check())
