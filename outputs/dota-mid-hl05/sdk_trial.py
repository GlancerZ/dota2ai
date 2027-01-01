"""Play the standalone script with full engine dispatch, without the server DK adapter.
A failed interface check cannot become a scored policy game.
"""
from portable import *
from magic import make,ACT
from score import write_csv
from engine import play,ROOT
from contextlib import contextmanager
import time
def diagnostic(src,tag,seconds,routes,cases=None,base=96211000,launch=None):
    cases=cases or [(0,2),(1,3),(2,4),(3,0),(4,1),(5,1),(5,0),(5,2)]
    assert len(routes)==len(cases)==8
    folder=HERE/'interfaces'/tag;folder.mkdir(parents=True,exist_ok=True)
    freeze(folder/'bot_generic.lua',src)
    freeze(folder/'plan.json',dumps(dict(source_hash=sha(src.encode()),seconds=seconds,
        engine=sha((HERE/'engine.py').read_bytes()),routes=routes,pairs=cases,base=base)))
    def run_slot(i):
        ra,di=[BOTS[j] for j in cases[i]]
        spec=fixture(ra,di,'sdk','sdk',base+i,seconds=seconds);name=tag+'_'+str(i)
        spec['match']=name
        f=H/(name+'.con')
        code,elapsed=(launch or play)(i,spec['seed'],ra,di,'hl3','hl3',horizon=seconds,tag=name,
            limit=max(52,int(seconds*.28)),sdk=src,dkroute=routes[i])
        raw=f.read_bytes() if f.is_file() else b''
        parts=(s.split(b'[VScript] ',1)[1] for s in raw.splitlines() if b'[VScript] ' in s)
        stream=b'\n'.join(s for s in parts if s.startswith(keep))+b'\n'
        (folder/(name+'.gz')).write_bytes(gzip.compress(stream,compresslevel=2,mtime=0))
        issues=re.findall(badlua,raw);d=events(stream);checks={}
        if not issues and raw.count(b'LANE_END ')==2:
            try:
                rows,checks=score(d,spec)
                checks+=['no_creep_orders'+str(j) for j,r in enumerate(rows) if r['issued']<2 or r['synced']<2]
                (folder/(name+'.json')).write_text(dumps(dict(rows=rows,errors=checks)))
            except (AssertionError,IndexError,KeyError,ValueError) as e:checks=['score rejected '+str(e)[:140]]
        else:checks=['incomplete']
        result=[]
        for p,h in enumerate([ra,di]):
            a=d[p,'A_GO'];finish=d[p,'LANE_END']
            obs=sum(int(x[2])!=2+p for x in d[p,'OB_END'])
            hit=int(finish[0][3]) if len(finish)==1 else -1
            result.append(dict(slot=i,route=routes[i],hero=h,seat=p,script_errors=len(issues),code=code,
                 seconds=elapsed,frames=len(d[p,'A_STATUS']),requested=len(a),
                 executed=sum(x[4]=='1' for x in a),orders=len(d[p,'OB_ORDER']),lh=hit,obs=obs,cast=len(d[p,'OB_CAST']),
                 start=d[p,'A_START'][0][0] if d[p,'A_START'] else -1,issues='|'.join(checks)))
        print(name,code,routes[i],[(s['hero'],s['lh'],s['obs'],s['orders']) for s in result],checks,issues[:1],flush=True)
        if not checks and not issues:
            f.unlink(missing_ok=True);f.with_suffix('.log').unlink(missing_ok=True)
        return result
    with (H/'active').open('a') as fp:
        fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with ThreadPoolExecutor(8) as pool:
            results=[r for group in pool.map(run_slot,range(8)) for r in group]
    write_csv(folder/'summary.csv',results)
    return results
def prototype():
    actor=make('v4',skills=ACT)
    return diagnostic(bundle(actor,145),'sdk1',145,['fallback']*5+['hero','shop','fallback'])
if __name__=='__main__':prototype()
