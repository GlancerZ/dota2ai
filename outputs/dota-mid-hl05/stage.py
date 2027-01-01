from pathlib import Path
import os,ctypes,sys
from engine import H as ROOT, C
src=Path(os.environ.get('DOTA_GAME',Path.home()/'Library/Application Support/Steam/steamapps/common/dota 2 beta/game')).expanduser().resolve()
def stage(slot):
    t=ROOT/('slot'+str(slot)); g=t/'game'
    assert not g.exists()
    clone=ctypes.CDLL(None,use_errno=True).clonefile
    (t/'home').mkdir(parents=True,exist_ok=True)
    for base,dirs,files in os.walk(src):
        rel=Path(base).relative_to(src)
        if rel==Path('.'):dirs[:]=['bin','core','dota']
        if rel==Path('dota'):dirs[:]=[n for n in dirs if n not in ('save','replays','rpt','shadercache')]
        dst=g/rel
        dst.mkdir(parents=True,exist_ok=True)
        for n in files:
            if rel==Path('dota') and not n.endswith(('.vpk','.gi','.inf')):continue
            f=Path(base)/n
            assert f.is_file() and not f.is_symlink()
            if f.suffix=='.vpk':(dst/n).symlink_to(f)
            else:
                if clone(bytes(f),bytes(dst/n),0)!=0:raise OSError(ctypes.get_errno(),n)
    for n in ['dota/cfg','dota/scripts/vscripts/bots','dota_addons/midlab/scripts/vscripts/bots']:(g/n).mkdir(parents=True,exist_ok=True)
    print('staged',t)
if __name__=='__main__':
    if not __debug__ or sys.platform!='darwin' or not src.is_dir():
        raise SystemExit("Set DOTA_GAME to the installed game directory on macOS and enable assertions.")
    assert 'ServerVersion=7031' in (src/'dota/steam.inf').read_text()
    assert not any(ROOT.glob('slot*/game'))
    # Four concurrent games for HL08. The optional mirror probe uses six.
    count=int(sys.argv[1]) if len(sys.argv)>1 else 4
    if not 1<=count<=8: raise SystemExit('Expected 1 to 8 slots')
    for i in range(count):stage(i)
