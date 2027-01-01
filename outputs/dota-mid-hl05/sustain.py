"""Second shop study: use reliable, unrestricted inventory, no allied consumable transfers."""
from stock import *
def sustain(k):
    names={
        'ring':'quelling_blade ring_of_regen circlet branches branches branches',
        'double':'quelling_blade ring_of_regen ring_of_regen faerie_fire faerie_fire',
        'armor':'quelling_blade ring_of_protection circlet branches branches branches',
        'regen':'quelling_blade ring_of_regen ring_of_regen gauntlets',
        'fire':'quelling_blade circlet circlet branches faerie_fire faerie_fire',
        'strong':'quelling_blade gauntlets gauntlets branches branches branches',
        'blades':'quelling_blade blades_of_attack',
        'branch':'quelling_blade circlet circlet branches branches branches',
        'speed':'quelling_blade gloves',
        'wind':'quelling_blade ring_of_regen gauntlets gauntlets',
        'mango':'quelling_blade circlet enchanted_mango enchanted_mango enchanted_mango faerie_fire faerie_fire'
    }
    value=outfit(names[k]);prices=json.loads((HERE/'analysis/prices.json').read_text())
    assert sum(prices[item] for item in value['opening'])<=600 and len(value['opening'])<=6
    return value
def study(source='v2',seed=94741000,tag='regen',slots=8,choices=('ring','double','regen','armor','strong','blades')):
    extra=dict(axe=1)
    players=roster(stats=scheme(source,dict(stats,**extra)))
    for i,k in enumerate(choices):
        players[k]=scheme(source,dict(sustain(k),**extra))
        run(tag+'_'+k,circle(k,'stats',seed+i*320,rot=i%5),players,slots=slots)
if __name__=='__main__':study()
