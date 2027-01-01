"""Add a health subsystem separately from timing and hold the original attack formula constant."""
from pathlib import Path
here=Path(__file__).resolve().parents[1]
def stocks(src):
    assert src.count('    if t<hold then return end')==1
    src=src.replace('local recover=false','local recover=false\nlocal stockAt,regenUntil,eatUntil=-1,-1,-1')
    if 'local cfg=PROFILE' not in src:src=src.replace('    local loc=bot:GetLocation()','    local cfg=PROFILE[id] or {}\n    local loc=bot:GetLocation()')
    src=src.replace('    if t<hold then return end','    if t<hold then return end\n'+(here/'scripts/stock.lua').read_text())
    src=src.replace('if hp<.155 then recover=true end','if hp<.155 and t>=regenUntil then recover=true end')
    return src
if __name__=='__main__':
    source=(here/'policies/hl03.lua').read_text()
    (here/'policies/stock.lua').write_text(stocks(source))
