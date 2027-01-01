from pathlib import Path
here=Path(__file__).resolve().parents[1]
path=here/'observer.lua'
s=path.read_text()
if 'hlPositions' not in s:
    s=s.replace('local function startObserver()','local function startObserver(trace)')
    i=s.index('    gm:SetDamageFilter')
    s=s[:i]+'    if trace then\n'+(here/'scripts/observer_ext.lua').read_text()+'    end\n'+s[i:]
    path.write_text(s)
p=here/'engine.py'
src=p.read_text()
if 'startObserver('+"""' +""" not in src and 'wants_trace' not in src:
    i=src.index("    lab=(HERE/'observer.lua')")
    src=src[:i]+"""    wants_trace='true' if '["collect"]=true' in header else 'false'
    lab=(HERE/'observer.lua').read_text()+'\\n'+lab.replace('function Activate()', 'function Activate() startObserver('+wants_trace+')')
"""+src[src.index('    for p in [ad/',i):]
    p.write_text(src)
