"""Add explicit aggro and spacing terms to the timing policy."""
from pathlib import Path
d=Path(__file__).resolve().parent
def policy(name='v3',parent='v2'):
    source=d.parent/'policies'
    s=(source/(parent+'.lua')).read_text()
    def edit(x,y):
        nonlocal s
        assert s.count(x)==1,x
        s=s.replace(x,y)
    edit(s[s.index('    local function unsafe'):s.index('    local function behind')],(d/'spatial.lua').read_text())
    edit(s[s.index('    if fd<1250 and not foe:IsInvulnerable() then'):],(d/'spacing.lua').read_text())
    edit("    if hp<.155 and t>=regenUntil then recover=true end", "    if hp<(cfg.red or .145) and t>=regenUntil then recover=true end")
    edit('    if hp>.76 then recover=false end','    if hp>(cfg.green or .73) then recover=false end')
    edit('    if hp<.30 and fd<520 and not best then return walk(behind(loc,235)) end', '    if hp<(cfg.kite or .30) and fd<max(490,botRange+56) and not best then return walk(behind(loc,258)) end')
    edit('    if step%8==0 then',"""    if step%8==0 then
        print(fmt('V5_ZONE %d %d %d %d %d %d %d %d %d %d',id,step,threatened,pokeZone,friend,front,bit(targetMe),bit(nearTower),bit(tanking),bit(recover)))""")
    (source/(name+'.lua')).write_text(s)
if __name__=='__main__':policy()
