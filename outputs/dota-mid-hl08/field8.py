"""Local HL08. Keep previous experiments immutable. Use two independent DK closures."""
from pathlib import Path
import sys,os,json,inspect,gzip,shutil,time
ROOT=Path(__file__).resolve().parent
SEVEN=ROOT.parent/'dota-mid-hl07'
sys.path.insert(0,str(SEVEN))
import base7 as b, run7, standard7
from base7 import lib,hl,BOTS,sub,score,sha
TMP=lib.ROOT/'work/scratch/hl8'
b.TEMP=lib.TEMP=hl.TEMP=TMP
def game(i,j,seed,blk,secs=600,a='new0',v='new1'):
    return dict(seed=seed,sides=[lib.arena.side(BOTS[i],a),lib.arena.side(BOTS[j],v)],block=blk,duration=secs)
def free():
    return shutil.disk_usage(TMP).free/(1024**3)
def init():
    standard7.check()
    standard7.install()
    lab=sub(hl.laboratory(),'function Activate()',"""function Activate()
    if GameRules.SetSameHeroSelectionEnabled then GameRules:SetSameHeroSelectionEnabled(true) end""")
    lab=sub(lab,'      Tutorial:AddBot(heroA,"mid","passive",true)',"""      if heroA==heroB then
        GameRules:SetSameHeroSelectionEnabled(true)
        GameRules:GetGameModeEntity():SetCustomGameForceHero(heroA)
      end
      Tutorial:AddBot(heroA,"mid","passive",true)""")
    lab=sub(lab,'      Tutorial:AddBot(heroB,"mid","passive",false)',"""      Tutorial:AddBot(heroB,"mid","passive",false)
      if heroA==heroB then
        local player=PlayerResource:GetPlayer(1)
        local hero=PlayerResource:GetSelectedHeroEntity(1)
        print("HL8_PICK",PlayerResource:GetSelectedHeroName(1),hero and hero:GetUnitName() or "-",tostring(player and player.SetSelectedHero))
        if player and player.SetSelectedHero and PlayerResource:GetSelectedHeroName(1)~=heroB then player:SetSelectedHero(heroB) end
      end
    end
    if i==7 and heroA==heroB then
        local hero=PlayerResource:GetSelectedHeroEntity(1)
        if hero and hero:GetUnitName()~=heroB then
            local new=PlayerResource:ReplaceHeroWith(1,heroB,600,0)
            print("HL8_REPLACED",new and new:GetUnitName())
        end
    end
    if i==18 and heroA==heroB then
        local hero=PlayerResource:GetSelectedHeroEntity(1)
        print("HL8_CHECK",PlayerResource:GetSelectedHeroName(1),hero and hero:GetUnitName() or "-")
        if hero and hero:GetUnitName()~=heroB then print("MID_REJECT mirror") end""")
    hl.laboratory=lambda:lab
    observer=sub(hl.observer(),'milestone=milestone+30','milestone=milestone+1')
    hl.observer=lambda:observer
    _,actors,_=run7.build('a03')
    origin=lib.dragon.scripts
    def both(*args):
        combined,shop=origin(*args)
        combined=sub(combined,'local dk,side,pid,origin,start,previous=', 'local function makeDK(seat8)\nlocal dk,side,pid,origin,start,previous=')
        combined=sub(combined,"pid=DRAFT[2][1]=='dragon_knight' and 0 or 1","pid=seat8")
        combined=sub(combined,'function Precache(ctx)','\nreturn runDK\nend\nfunction Precache(ctx)')
        combined=sub(combined,"GameRules:GetGameModeEntity():SetContextThink('dkOrders',runDK,0.01)","""for p8=0,1 do
            if DRAFT[p8+2][1]=='dragon_knight' then
                GameRules:GetGameModeEntity():SetContextThink('dkOrders'..p8,makeDK(p8),0.01)
            end
        end""")
        return combined,shop
    lib.dragon.scripts=both
    # Keep the original LAN launcher, only lift its non-mirror assertion in this process.
    source=sub(inspect.getsource(lib.engine._play),' and rad!=dire','')
    # Guard the live subprocess, including pathological engine log growth.
    lib.engine._hl8_free=free
    source=sub(source,"                time.sleep(.4)", """                time.sleep(.4)
                if _hl8_free()<4 or log.stat().st_size>24*1024**2 or (console.exists() and console.stat().st_size>24*1024**2):
                    break""")
    exec(compile(source,'<hl08-private>', 'exec'),lib.engine.__dict__)
    return actors
def program(w):
    s=b.policy(w)
    s=sub(s,'t<264 and','t<600 and')
    s=sub(s,'t>=112 and t<265','t>=112 and t<507')
    return sub(s,'local cycle=t<180 and 120 or 240','local cycle=t<180 and 120 or (t<300 and 240 or (t<420 and 360 or 480))')
def clear(key,j):
    for f in [TMP/(key+'.con'),TMP/(key+'.log'),TMP/f'slot{j}/game/dota/console.log']:
        f.unlink(missing_ok=True)
def probe(secs=600):
    a=init()
    src=program(json.loads((b.models/'a03.json').read_text()))
    lib.validate(hl.player(),hl.laboratory(),*lib.common_header(*game(5,5,1,0)['sides'],a,src))
    def test(j):
        key=f'probe8_{j}'
        case=dict(game(j,j,251000000+j,j,secs),match=key)
        try:
            stream,wall=lib.play(j,case,a,src,key)
            (TMP/(key+'.gz')).write_bytes(gzip.compress(stream,compresslevel=1))
            rows,issues=lib.lanescore(stream,case)
            d=score.events(stream)
            print(j,BOTS[j],wall,issues,[(r['verified_lh'],r['deny'],len(d[p,'V5_CHOICE'])) for p,r in enumerate(rows)],'free',round(free(),2))
            clear(key,j)
        except Exception:
            import traceback
            traceback.print_exc()
    assert free()>5
    with lib.active(6):
        hl.deploy(6,'hl08')
        print('deployed',free())
        with lib.ThreadPoolExecutor(6) as pool:list(pool.map(test,range(6)))
if __name__=='__main__':probe(int(sys.argv[1]))
