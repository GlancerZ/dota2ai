"""Item-only control and latency-neutral public game snapshots."""
import sys
from arena import *
def outfit(s):
    return {'opening':['item_'+n for n in s.split()],'rate':.33}
stats=outfit('quelling_blade circlet circlet branches branches branches')
def opening():
    return run('gear',allpairs('gear','hl03',90001000),roster(gear=scheme('hl03',stats)))
if __name__=='__main__':opening()
