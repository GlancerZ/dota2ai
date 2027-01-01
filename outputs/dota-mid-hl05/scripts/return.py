"""Delayed use of an existing TP scroll; public own-tower compatibility for DK."""
from pathlib import Path
d=Path(__file__).resolve().parent
def generate(name='travel',parent='v3'):
    s=(d.parent/'policies'/(parent+'.lua')).read_text()
    s=s.replace('local heldUnit=nil','local nextTP=-1\nlocal heldUnit=nil')
    key='    if recover or unsafe(loc) then return walk(home) end'
    assert s.count(key)==1 and 'local nextTP=-1' in s
    s=s.replace(key,(d/'return.lua').read_text()+key)
    (d.parent/'policies'/(name+'.lua')).write_text(s)
def dk():
    f=d.parent/'dragon.lua'
    s=f.read_text()
    if 'function U:GetFriendlyMidTower' in s:return
    src="""function U:GetFriendlyMidTower()
    local a=scan(13000,false,DOTA_UNIT_TARGET_BUILDING,function(x)
        return string.find(x:GetUnitName(),'_tower1_mid',1,true)
    end)
    return a[1]
end
function U:GetFacing() return self.raw:GetAnglesAsVector().y end
"""
    assert s.count('-- INCLUDE_SHARED')==1
    f.write_text(s.replace('-- INCLUDE_SHARED',src+'-- INCLUDE_SHARED'))
if __name__=='__main__':
    import sys
    generate()
    if 'adapter' in sys.argv:dk()
