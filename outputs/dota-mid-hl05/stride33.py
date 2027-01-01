"""Compare small and larger sideways movement using the same last-hit, harass
and threat priorities. Report physical displacement and raw match outcomes."""
from champions import *
from scripts import circle
from verify import LuaRuntime
import arms,rhythm
from profile5 import table,events
from statistics import median
import csv
def guide():
    pro=HERE/'analysis/rhythm_pro.csv';f=HERE/'analysis/footwork.csv'
    a=list(csv.DictReader(pro.open()));d=list(csv.DictReader(f.open()))
    g={}
    for name,heroes,k in [('ranged',RANGED,'archer'),('melee',MELEE,'melee')]:
        x=[float(r['lateral']) for r in a if r['hero'] in heroes]
        edge=[float(next(r for r in d if r['typ']==k and r['health']=='all' and int(r['band'])==b)['lateral75']) for b in range(4)]
        g[name]=dict(rate=round(median(x),3),edge=edge)
    freeze(HERE/'analysis/arc33.json',dumps(dict(table=g,movement=sha(pro.read_bytes()),separation=sha(f.read_bytes()))))
    return lua(g)
def schema(base,tag):
    p=retrieve(base)
    source='code_'+tag
    s=circle.augment(configuration(p['source']),guide())
    LuaRuntime().compile(s)
    freeze(HERE/'policies'/(source+'.lua'),s)
    shared=change(p,source=source)
    def trial(key,settings):
        y=snapshot_actor(tag+key,alter(shared,arcStep=settings),'Apply a bounded lateral offset to the current safe hold point.',[base])
        return alter(y,arcTrace=True)
    return shared,dict(trial=trial('wide',1.04),short=trial('close',.62)),p
def study(base='paired_air',tag='arc33',seed=134000000,n=1):
    shared,arms0,p=schema(base,tag)
    arms.run_study(tag,shared,arms0,BOTS,BOTS,int(seed),int(n),rival=p)
    return report(tag)
def report(tag):
    rhythm.report(tag)
    z={(r['match'],int(r['seat'])):r for r in csv.DictReader((BASE/tag/'rhythm.csv').open())}
    out=[]
    for r,d in events(rows(tag)):
        if r['policy']=='rival':continue
        p=r['seat']
        walk=d[p,'V5_CIRCLE']
        if (r['match'],p) not in z:continue
        a=z[r['match'],p]
        out.append(dict(match=r['match'],seat=p,hero=r['hero'],policy=r['policy'],attempts=len(walk),
            **{k:float(a[k]) for k in ('speed','lateral','forward','reversal','stationary','health')},
            **{k:r[k] for k in ('lh','deny','opp_lh','netxp','deaths','hurt1','hurt2','hurt3')}))
    table(out,'policy','attempts speed lateral forward reversal stationary health lh deny opp_lh netxp deaths hurt1 hurt2 hurt3')
    write_csv(BASE/tag/'circle.csv',out)
    return out
def test():
    from scripts import phase,soften,ramp,race
    a,q,p=schema('paired_air','arc33')
    check(dict(reference=a,rival=p,**q))
    s=configuration(a['source'])
    for fn in [phase,soften,ramp]:
        s=fn.augment(s)
    LuaRuntime().compile(race.augment(s,configuration('contest1')))
if __name__=='__main__':
    job,*args=sys.argv[1:]
    {'study':study,'test':test,'report':report}[job](*args)
