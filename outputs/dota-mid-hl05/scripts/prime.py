"""Slow only the pre-match startup, allowing both Lua VM instances to finish loading."""
from pathlib import Path
d=Path(__file__).resolve().parent.parent
p=d/'engine.py'
s=p.read_text()
original="""    lab=(lane/'lab.lua').read_text()"""
edit=original+"""
    # Delay forcing the horn (not the in-game clock). A race can otherwise leave
    # a Valve bot controlling shopping or introduce a 500+ ms order delay.
    assert lab.count('if i==5 then')==1 and lab.count('if i==10 then')==1
    lab=lab.replace('if i==5 then','if i==21 then').replace('if i==10 then','if i==26 then')"""
if edit not in s:
    assert s.count(original)==1
    p.write_text(s.replace(original,edit))
