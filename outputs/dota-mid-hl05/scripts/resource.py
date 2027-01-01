"""Price the free attack forgone by casting. Charge only the best replacement in a group."""
from pathlib import Path
d=Path(__file__).resolve().parent.parent/'policies'
def generate(child='v9',parent='v8'):
    s=(d/(parent+'.lua')).read_text()
    def edit(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    key='            if untilHit<soon and d<1170'
    edit(key,'''            -- Evaluate the opportunity actually displaced by using mana now.
            -- A far or contested caster and an occupied attack have lower alternatives.
            m.basic=0
            if extra<140 and cd<.49 and z>.06 then
                local freely=max(.04,1-extra/151)*max(.22,1-cd/.59)
                local window=untilHit<1.04 and .77 or (slope<20 and n<1 and .41 or .61)
                if untilHit<-.24 then window=.14 end
                m.basic=window*freely*max(.09,1-.76*risk)
            end
'''+key)
    if 'local g1,h1,e1=followUp(x)' in s:
        edit('        local g1,h1,e1=followUp(x)', '''        local g1,h1,e1=followUp(x)
        if k==5 then
            m.basic=max(m.basic or 0,hit0*(1-.42*risk),(hit1 or 0)*.8*(1-.55*risk))
        end''')
    else:
        key='        -- A last hit consumes the next attack cycle.'
        edit(key,'''        if k==5 then m.basic=max(m.basic or 0,hit0*(1-.42*risk),hit1*.8*(1-.55*risk)) end
'''+key)
    edit('            local cs,maybe,crowd=0,0,0','            local cs,maybe,crowd,alternative=0,0,0,0')
    edit('                            if v.u==best then add=add*.53 end','''                            if v.u==best then add=add*.76 end
                            alternative=max(alternative,v.m.basic or 0)''')
    edit('            if hit>0 and cs>0 then utility=utility+.11 end','''            utility=utility-alternative*(cfg.replace or .59)
            if hit>0 and cs>0 then utility=utility+(cfg.combo or .19) end
            if cs>=2 then utility=utility+.17 end
            if mana>bot:GetMaxMana()*.88 then utility=utility+.11 end''')
    edit('local extra=(best and (kind==5 and .62 or .29) or soon<.20 and .15 or 0)', 'local extra=(best and (kind==5 and .51 or .28) or soon<.20 and .12 or 0)')
    (d/(child+'.lua')).write_text(s)
if __name__=='__main__':
    import sys
    generate(*sys.argv[1:])
