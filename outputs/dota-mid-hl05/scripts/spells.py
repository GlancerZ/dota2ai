"""Give the heuristic policy additional legal actions, evaluated on visible creep groups."""
from pathlib import Path
here=Path(__file__).resolve().parent
def generate(child='v4',parent='travel'):
    root=here.parent/'policies';s=(root/(parent+'.lua')).read_text()
    def edit(x,y):
        nonlocal s
        assert s.count(x)==1,x
        s=s.replace(x,y)
    edit('        local d=dist(loc,p)\n        local extra=', '        m.slope=slope\n        local d=dist(loc,p)\n        local extra=')
    start="    if ranged and fd<440 and hp<.57"
    edit(start,(here/'nukes.lua').read_text()+start)
    # In fight/farm hybrid mode, retain defensive spells but preserve enough mana
    # for using a nuke on the next ranged creep.
    edit("        if name=='nevermore' and (fd<70", """        if cfg.magic~=false and hp>.42 and name~='windrunner' and name~='ember_spirit' and
           (bot:GetMana()/max(1,bot:GetMaxMana())<(cfg.spend or .68) or name=='nevermore') then return end
        if name=='nevermore' and (fd<70""")
    edit("local nextTP=-1","local learned={}\nlocal nextTP=-1")
    edit("    local function stampUnit(u)",(here/'inspect_skill.lua').read_text()+"    local function stampUnit(u)")
    (root/(child+'.lua')).write_text(s)
if __name__=='__main__':generate()
