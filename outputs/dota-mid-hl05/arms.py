"""Matched fixed-opponent multi-arm learning comparisons. Equal sampling per role/side.
Multiple arms share a reference, so pairwise differences are correlated."""
from champions import *
from aggro26 import plan
from profile5 import table
from statistics import mean
def run_study(tag,ref,alternate,controlled,foes,seed,rounds=1,rival=None):
    assert not {'reference','rival'}&set(alternate)
    assert 'trial' in alternate and all(k.isalpha() for k in alternate)
    assert len(controlled)==len(set(controlled))
    a=dict(reference=ref,rival=rival or ref,**alternate)
    check(a)
    cases=plan(controlled,foes,['reference',*alternate],int(seed),int(rounds))
    assert len(cases)==2*int(rounds)*sum(int(h!=j) for h in controlled for j in foes)*(1+len(alternate))
    assert len(cases)==len(set(x['seed'] for x in cases))
    run(tag,cases,a)
    return assess(tag)
def assess(tag):
    raw=rows(tag)
    assert all(x['foe']=='rival' for x in raw if x['policy']!='rival')
    choices=sorted({x['policy'] for x in raw}-{'reference','rival'})
    assert choices and 'trial' in choices
    seats=[dict(x,learning=grade(x)) for x in raw if x['policy']!='rival']
    table(seats,'policy','lh deny lh3 opp_lh netxp netgold deaths kills hurt1 hurt2 hurt3 learning')
    stats=[]
    for arm in choices:
        g=[dict(x,policy='trial' if x['policy']==arm else 'reference') for x in raw if x['policy'] in (arm,'reference')]
        out=compare_as(g,arm)
        write_csv(BASE/tag/(arm+'_controlled.csv'),out)
        stats.extend(dict(arm=arm,**r) for r in out)
    write_csv(BASE/tag/'arms.csv',stats)
    return stats
if __name__=='__main__':
    for name in sys.argv[1:]:assess(name)
