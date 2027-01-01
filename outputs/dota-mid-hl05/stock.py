from openings import *
def kit(name,hero):
    if name=='stats':return stats
    primary=dict(nevermore='slippers',puck='mantle',ember_spirit='slippers',dragon_knight='gauntlets')
    base=primary.get(hero,'circlet')
    if name=='fire':return outfit('quelling_blade circlet circlet branches faerie_fire faerie_fire')
    if name=='med':return outfit('quelling_blade circlet faerie_fire faerie_fire flask flask')
    if name=='tree':
        if hero=='dragon_knight':return kit('med',hero)
        return outfit('quelling_blade circlet faerie_fire faerie_fire tango flask')
    if name=='grow':
        return outfit('quelling_blade '+base+' '+base+' faerie_fire flask'+(' branches' if base!='circlet' else ''))
    if name=='force':return outfit('quelling_blade faerie_fire faerie_fire faerie_fire faerie_fire faerie_fire')
    if name=='health':return outfit('quelling_blade gauntlets gauntlets branches faerie_fire faerie_fire')
    raise ValueError(name)
def hero_kit(k):return {h:kit(k,h) for h in BOTS}
def run_stock():
    players=roster(gear=scheme('hl03',stats))
    for i,k in enumerate(['med','fire','tree','grow','force']):
        players[k]=scheme('stock',{},hero_kit(k))
        run('kit_'+k,circle(k,'gear',93450160+i*225),players)
if __name__=='__main__':run_stock()
