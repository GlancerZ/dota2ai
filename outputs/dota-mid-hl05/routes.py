"""Select the score table for the hero currently controlled. The same Lua
runs for both sides. Each table is read-only and has no access to the caster.
This is independent from per-hero activation and shrinkage in cfg."""
from champions import BOTS,configuration
from scripts.race import edit
from verify import LuaRuntime
import random

CHOICES={'raceScore':('test','timing',{'contest1','contest1_old','creep_race_base','creep_race_corr'}),
         'preferAttack':('x','preferAttack',{'press1','deny1','advantage1'})}

def table_src(name,kind):
    arg,selector,keys=CHOICES[kind]
    assert name in keys
    code=configuration(name)
    if kind=='raceScore':code=code[code.index('local nodes='):]
    return code+'\nreturn '+selector+'\n'

def insert(source,kind,base,exceptions):
    if not exceptions:return source
    arg,selector,keys=CHOICES[kind]
    assert base in keys and set(exceptions)<=set(BOTS)
    assert set(exceptions.values())<=keys-{base}
    i=source.index('local function decide(')
    head,body=source[:i],source[i:]
    assert table_src(base,kind).split('\nreturn ')[0].strip() in head
    # Lua evaluates the right hand side before the new binding is in scope.
    add='local '+kind+'=(function(common)\n    local overrides={}\n'
    for item in sorted(set(exceptions.values())):
        add+='    do local score=(function()\n'+table_src(item,kind)+'    end)()\n'
        for hero in sorted(exceptions):
            if exceptions[hero]==item:add+='    overrides.'+hero+'=score\n'
        add+='    end\n'
    add+='    return function(x,hero) local score=overrides[hero] or common return score(x) end\nend)('+kind+')\n'
    body=edit(body,kind+'('+arg+')',kind+'('+arg+',name)')
    return head+add+body

def verify(code,kind,base,exceptions):
    head=code[:code.index('local function decide(')]
    vm=LuaRuntime()
    get=vm.execute(head+'\nreturn '+kind+'\n')
    rng=random.Random(24745)
    for h in BOTS:
        expected=vm.execute(table_src(exceptions.get(h,base),kind))
        for k in range(49):
            values=[rng.uniform(-.5,1.8) for _ in range(35)]
            values[:2]=[k%2,(k//2)%2]
            x=vm.table_from(values)
            assert get(x,h)==expected(x)
    print(kind,base,'verified',49*len(BOTS),'calls')
