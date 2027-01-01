"""Read numeric ward configuration from the installed, unmodified Dota 2 VPK directory."""
import struct,re,json
from base7 import lib,HERE
def data():
    root=lib.ROOT/'work/scratch/hl5-lab/slot0/game/dota'
    path=(root/'pak01_dir.vpk').resolve()
    with path.open('rb') as f:
        magic,version,size,*_=struct.unpack('<7I',f.read(28))
        assert magic==0x55aa1234 and version==2
        tree=f.read(size)
    ix=0
    def string():
        nonlocal ix
        end=tree.index(b'\0',ix);s=tree[ix:end];ix=end+1
        return s
    while (ext:=string()):
        while (directory:=string()):
            while (name:=string()):
                _,pre,arc,off,n,term=struct.unpack_from('<IHHIIH',tree,ix)
                assert term==65535
                inline=tree[ix+18:ix+18+pre]
                ix+=18+pre
                if directory==b'scripts/npc' and name==b'items' and ext==b'txt':
                    v=path.with_name('pak01_%03d.vpk'%arc) if arc!=32767 else path
                    with v.open('rb') as body:
                        body.seek(off if arc!=32767 else off+28+size)
                        return (inline+body.read(n)).decode(errors='replace')
    raise ValueError('items.txt missing')
if __name__=='__main__':
    txt=data()
    out={}
    for key in ['item_ward_observer','item_ward_sentry','item_ward_dispenser']:
        i=txt.index('"'+key+'"')
        z=txt.index('{',i);n=1;j=z+1
        while n:
            n+=(txt[j]=='{')-(txt[j]=='}')
            j+=1
        s=txt[z:j]
        parsed={k:v for k,v in re.findall(r'^\s*"(\w+)"\s*"([-.\d ]+)"',s,re.MULTILINE)
             if re.search(r'cost|stock|duration|radius|vision|time|cooldown|charges',k,re.I)}
        print(key,parsed)
        out[key]=parsed
    (HERE/'item_rules.json').write_text(json.dumps(out,indent=2)+'\n')
