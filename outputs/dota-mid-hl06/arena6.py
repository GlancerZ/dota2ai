"""HL06. Offline LAN only. Use cloned lab slots, never change HL05 or the Steam installation."""
from pathlib import Path
import sys,os,shutil,subprocess,hashlib,json,gzip,fcntl,re,math,copy
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'dota-mid-hl05'
ROOT=HERE.parents[1]
TEMP=ROOT/'work/scratch/hl6-dev'
sys.path.insert(0,str(OLD))
from champions import retrieve
import engine, arena, dragon, integrate, score
from arena import fixture,assign,configuration,lua,sha,dumps,BOTS,freeze
from roster import settings
from verify import LuaRuntime
original=engine.C
basis=OLD/'modes/courier2'
def sub(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
@contextmanager
def active(jobs):
    TEMP.mkdir(parents=True,exist_ok=True)
    with (engine.H/'active').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for j in range(jobs):
            src=engine.H/('slot'+str(j))
            dst=TEMP/src.name
            if not dst.exists():
                subprocess.run(['cp','-cR',str(src),str(dst)],check=True)
            assert dst.resolve().parent==TEMP.resolve() and dst.resolve()!=src.resolve()
            assert 'ClientVersion=7031' in (dst/'game/dota/steam.inf').read_text()
            assert (dst/'game/dota/pak01_dir.vpk').is_file()
            for parent in [dst/'game/dota',dst/'game/dota_addons/midlab']:
                assert (parent/'scripts/vscripts/bots').resolve().is_relative_to(dst.resolve())
        old=engine.H
        engine.H=TEMP
        try:yield
        finally:engine.H=old
def stage(player,lab,name='field'):
    env=TEMP/name
    env.mkdir(parents=True,exist_ok=True)
    lane=env/'lane'
    lane.mkdir(exist_ok=True)
    for f in ('config00.lua','lane/hero_selection.lua','lane/addoninfo.txt'):
        shutil.copyfile(original/f,env/f)
    (lane/'player.lua').write_text(player)
    (lane/'lab.lua').write_text(lab)
    engine.C=env
def common_header(a,b,actors,src):
    profile={i:assign(actors[v['policy']],v['hero']) for i,v in enumerate([a,b])}
    return 'local PROFILE='+lua(profile)+'\nlocal MATRIX={}\nlocal EXPLORE=false\n',src
def validate(player,lab,header,src):
    vm=LuaRuntime()
    config=(original/'config00.lua').read_text()+'\n'+settings()
    base=integrate.patch(player,src)
    combined,shop=dragon.scripts(config,header,base,lab)
    for s in (config+'\n'+header+'\nlocal HOME_MODEL,AWAY_MODEL={},{}\n'+base,(OLD/'observer.lua').read_text()+combined,shop):
        vm.compile(s)
def play(j,game,actors,src,tag):
    a,b=game['sides']
    h,program=common_header(a,b,actors,src)
    code,wall=engine.play(j,game['seed'],a['hero'],b['hero'],'hl3','hl3',horizon=game['duration'],speed=16,
        tag=tag,limit=max(110,int(game['duration']*.4)),program=program,header=h)
    con=TEMP/(tag+'.con');log=TEMP/(tag+'.log')
    raw=(con if con.exists() else log).read_bytes()
    err=re.findall(arena.badlua,raw)
    if err or raw.count(b'LANE_END ')!=2:
        raise RuntimeError((tag,code,wall,err[:2],raw[-230:]))
    lines=(s.split(b'[VScript] ',1)[1] for s in raw.splitlines() if b'[VScript] ' in s)
    stream=b'\n'.join(s for s in lines if s.startswith(arena.keep))+b'\n'
    return stream,wall


def lanescore(stream,game):
    # Ward kills increment GetLastHits. Audit their count independently first.
    data=score.events(stream);raw=[]
    for p in (0,1):
        end=data[p,'LANE_END'][0]
        n=int(end[3])
        t0=float(data[p,'A_START'][0][0])
        deadline=t0+float(end[2])+.001
        removed=[float(a[0]) for a in data[p,'OB_REMOVE'] if int(a[3])==1-p and float(a[0])<=deadline]
        cs=sum(int(a[2])!=p+2 and float(a[0])<=deadline for a in data[p,'OB_END'])
        raw.append((n,len(removed),cs))
        end[3]=str(n-len(removed))
        for a in data[p,'A_STATUS']:
            a[11]=str(int(a[11])-sum(t<=float(a[1])+t0+.0001 for t in removed))
    rows,reasons=score.score(data,game)
    for p,(n,ward,cs) in enumerate(raw):
        rows[p].update(engine_lh=n,ward_lh=ward,verified_lh=cs)
    return rows,reasons
