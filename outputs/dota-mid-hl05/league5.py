"""Closed-loop match comparison and bounded optimizer. All schedules are training only."""
from evolution import *
from magic import make,ACT,DEFENSE
from contrast import compare
from profile5 import rows
import sys
def timing(v='v6'):
    # Default, standard perturbation, inclusive lower and upper bounds.
    bounds=dict(early=(.35,.104,.12,.72),earlyDn=(.34,.115,.12,.75),
              pressure=(.20,.095,.025,.45),patience=(.065,.055,-.045,.204),
              reserve=(.93,.29,.28,1.65),miss=(.31,.14,.03,.86),
              reach=(117,49,35,244),advance=(.076,.044,-.018,.210),
              follow=(.20,.076,.04,.39),retry=(1.04,.27,.48,1.5))
    if v=='v6':bounds.update(look=(.36,.235,.00,.96),abort=(.805,.136,.48,.997))
    return bounds
def positions(stride=True):
    bounds=dict(prep=(.43,.27,.12,1.6),offset=(420,95,205,660),
             trade=(1.34,.48,.4,2.6),flee=(.66,.26,.08,1.5),
             draw=(1,.7,.2,3.2),bold=(.83,.15,.37,1.1),
             edgeHp=(.14,.12,-.14,.5),close=(125,63,14,282),standoff=(96,55,18,230),
             kite=(.30,.081,.115,.47),soft=(.57,.13,.2,.95))
    if stride:bounds.update(mix=(.79,.23,.04,1.),sideways=(.60,.27,.02,1.))
    return bounds
def casting():
    return dict(nuke=(1.02,.18,.48,1.56),scarce=(.25,.25,0,1.2),
             poke=(.49,.22,.11,1.14),spellScale=(1.,.12,.7,1.35),
             spellPhys=(.76,.2,.15,1.),rangeValue=(1.25,.23,.77,1.93),
             spend=(.68,.17,.23,1.),trade=(1.34,.36,.62,2.4))
def matched(champion,candidate,tag,seed,n=1,collect=False):
    def tagtrace(a):return dict(a,config=dict(a['config'],collect=collect))
    a=tagtrace(champion);b=tagtrace(candidate)
    actors=roster(parent=a,child=b)
    run(tag,allpairs('child','parent',seed,rounds=n),actors)
    out=compare(rows(tag),'child','parent')
    write_csv(BASE/tag/'contrast.csv',out)
    return out
def contest(tag,start,bounds,base,generations=3,pairs=5,spread=1,alpha=.45,shrink=(.58,.28,.14),challenges=1):
    evo=Search(tag,start,bounds,base,spread,alpha,pairs,shrink)
    candidate=evo.fit(generations)
    if challenges:
        report=matched(start,candidate,tag+'_check',base+70000,n=challenges)
        print(tag,'check',[(x['metric'],x['diff'],x['lo'],x['hi']) for x in report if x['metric'] in ['lh','xp','deaths','value']],flush=True)
    return candidate
def candidate(tag,gen):
    return json.loads((LEARN/tag/f'gen{gen:02}.json').read_text())['candidate']
def prepare(base):
    profile=make(base,skills=ACT)
    for name,b in [('tempo',timing(base)),('movement',positions(base in ['v5','v6'])),('spells',casting())]:
        for h in BOTS:
            a=assign(profile,h)
            for key,(v,s,lo,hi) in b.items():
                assert lo<=a.get(key,v)<=hi
                assert key in configuration(profile['source']),key
        print(name,len(b),'eligible')
if __name__=='__main__':prepare('v6')
