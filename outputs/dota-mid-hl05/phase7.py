"""Prepare and verify a sequence of same-hero, same-item changes after the timing tests."""
from magic import *
from scripts.instrument import augment
from scripts.pending import instrument
from scripts.protect import generate as guard
from scripts.resource import generate as cost
from spellfit import export as calibrate
from verify import check
from pathlib import Path
import sys
STORE=HERE/'analysis/choice7.json'
def prepare(parent,mix):
    assert parent in ('v4','v5','v6')
    assert 0<=mix<=1
    freeze(STORE,dumps(dict(parent=parent,mix=mix,build='DEFENSE')))
    root=HERE/'policies'
    calibrate(parent,'learnedArc')
    src=instrument(augment((root/'learnedArc.lua').read_text()))
    freeze(root/'v7.lua',src)
    for name,fn,arg in [('v8',guard,'v7'),('v9',cost,'v8')]:
        src=root/(name+'.lua')
        if not src.exists():fn(name,arg)
    check(dict((k,actor(k)) for k in [parent,'v7','v8','v9']))
def actor(name,collect=True):
    setup=json.loads(STORE.read_text())
    return make(name,skills=DEFENSE,mix=setup['mix'],collect=collect)
def smoke():
    ts=[(0,1),(1,2),(2,3),(3,4),(4,5),(5,0),(5,3),(0,4)]
    actors=roster(check8=actor('v8'),check9=actor('v9'))
    run('smoke9',[fixture(BOTS[i],BOTS[j],'check8','check9',95351000+k,k) for k,(i,j) in enumerate(ts)],actors)
def match(i):
    parent=json.loads(STORE.read_text())['parent']
    tag,alt={7:('arc7',parent),8:('guard8','v7'),9:('cost9','v8')}[i]
    test='v'+str(i);actors=roster(**{test:actor(test),alt:actor(alt)})
    run(tag,allpairs(test,alt,95350000+i*1000),actors)
def interfaces():
    import market2,sdk_trial
    market2.probe(market2.run)
    market2.report()
    sdk_trial.prototype()
if __name__=='__main__':
    for q in sys.argv[1:]:
        if q.startswith('prepare'):
            _,p,m=q.split(':');prepare(p,float(m))
        elif q=='interfaces':interfaces()
        elif q=='smoke':smoke()
        elif q in ['7','8','9']:match(int(q))
        else:raise ValueError(q)
