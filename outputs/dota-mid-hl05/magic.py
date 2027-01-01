"""Six hero-specific skill priorities and experimental comparisons."""
from sustain import *
ACT=dict(
windrunner=['windrunner_powershot','windrunner_windrun','windrunner_shackleshot'],
void_spirit=['void_spirit_resonant_pulse','void_spirit_dissimilate','void_spirit_aether_remnant'],
nevermore=['nevermore_shadowraze1','nevermore_dark_lord','nevermore_frenzy'],
puck=['puck_illusory_orb','puck_waning_rift','puck_phase_shift'],
ember_spirit=['ember_spirit_sleight_of_fist','ember_spirit_flame_guard','ember_spirit_searing_chains'],
dragon_knight=['dragon_knight_elder_dragon_form','dragon_knight_breathe_fire','dragon_knight_dragon_tail'])
DEFENSE={h:([v[1],v[0],v[2]] if h in ('ember_spirit','windrunner','puck') else list(v)) for h,v in ACT.items()}
def make(version,kit='branch',skills=None,heroes=None,**kw):
    base=dict(axe=1,**sustain(kit));base.update(kw)
    config={}
    for h in BOTS:
        a=dict(skills=skills[h]) if skills else {}
        a.update((heroes or {}).get(h,{}));config[h]=a
    return scheme(version,base,config)
def trials():
    p=roster(lane=make('v3'),transport=make('travel',collect=True),spell=make('v4',skills=ACT,collect=True),defend=make('v4',skills=DEFENSE))
    run('tp3',allpairs('transport','lane',95001100),p)
    run('spell4',allpairs('spell','transport',95002100),p)
    run('magic4',circle('defend','spell',95004100,rounds=2,rot=1),p)
def smoke():
    p=roster(attack=make('v4',skills=ACT,collect=True,diagnose=True),defend=make('v4',skills=DEFENSE,collect=True,diagnose=True))
    pairs=[(0,1),(1,2),(2,3),(3,4),(4,5),(5,0),(5,3),(0,4)]
    cases=[fixture(BOTS[i],BOTS[j],'attack','defend',95000010+k,k) for k,(i,j) in enumerate(pairs)]
    run('spellsdk',cases,p)
if __name__=='__main__':
    if 'smoke' in sys.argv:smoke()
    else:trials()
