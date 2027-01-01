from pathlib import Path
import csv
d=Path(__file__).resolve().parent
pol=d.parent/'policies'
def measure():
    s=(pol/'v3.lua').read_text()
    mark="    if heldUnit then"
    assert s.count(mark)==1
    if 'V5_GEOM' not in s:
        s=s.replace(mark,(d/'measure.lua').read_text()+mark)
        (pol/'v3.lua').write_text(s)
def build(child='v5',parent='v4'):
    rows=list(csv.DictReader(open(d.parent/'analysis/footwork.csv')))
    def lut(group):
        vals=[(r['gap50'],r['lateral50']) for r in rows if r['typ']==group and r['health']=='all']
        assert len(vals)==4
        return '{'+','.join('{'+a+','+b+'}' for a,b in vals)+'}'
    header='local anchor,rotateAt,flank=nil,-1,1\nlocal strideM='+lut('melee')+'\nlocal strideR='+lut('archer')+'\n'
    s=(pol/(parent+'.lua')).read_text()
    assert 'V5_GEOM' in s
    key="    if unsafe(stand) then"
    assert s.count(key)==1
    s=header+s.replace(key,(d/'footwork.lua').read_text()+key)
    (pol/(child+'.lua')).write_text(s)
if __name__=='__main__':
    import sys
    if 'measure' in sys.argv:measure()
    else:build()
