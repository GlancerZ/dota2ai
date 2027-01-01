"""One-shot diagnostics. These isolated sessions are never included in scores."""
from pathlib import Path
import concurrent.futures as cf,fcntl,shutil
import engine
from engine import HERE,H,BOTS
from arena import lua
from openings import outfit
C=engine.C
test=r"""
    if t>nextStudy then
        nextStudy=nextStudy+12
        local function show(key) return GetItemStockCount and GetItemStockCount('item_'..key) or '?' end
        local nc=GetNumCouriers and GetNumCouriers() or -1
        local c=nc>0 and GetCourier(0) or nil
        print('TEST_SHOP '..id..' '..fmt('%.2f',t)..' '..bot:GetGold()..' '..show('flask')..' '..show('tango')..' '..show('ward_observer')..' '..show('faerie_fire')..' '..nc..' '..(exists(c) and c:GetUnitName() or '?'))
        for i=0,16 do
            local u=bot:GetItemInSlot(i)
            if exists(u) then print('TEST_INV '..id..' '..t..' '..i..' '..u:GetName()..' '..u:GetCurrentCharges()) end
        end
        if not studied and t>3 then
            for i=0,9 do
                local a=bot:GetAbilityInSlot(i)
                if exists(a) then
                    local key=a:GetName()
                    local info={id,i,key,a:GetLevel(),a:GetCastPoint(),a:GetCastRange(),a.GetAOERadius and a:GetAOERadius() or -1,a.GetAbilityDamage and a:GetAbilityDamage() or -1,a:GetManaCost()}
                    if a:GetLevel()>0 then
                        for _,f in ipairs({'damage','radius','speed','area_of_effect','width','shadowraze_damage','shadowraze_range','shadowraze_radius','start_radius','end_radius','distance','arrow_speed','arrow_width','AbilityDamage','pulse_damage','flame_guard_dps','duration','effect_radius','max_distance','cast_range'}) do
                            local v=a:GetSpecialValueInt(f)
                            if v~=0 then info[#info+1]=f..'='..v end
                        end
                    end
                    print('TEST_AB '..table.concat(info,' '))
                end
            end
            studied=true
        end
    end
"""
def laboratory(slot,lab,player=None):
    cfg=H/f'inspect{slot}'
    lane=cfg/'lane';lane.mkdir(parents=True,exist_ok=True)
    for key in ['config00.lua','lane/hero_selection.lua','lane/addoninfo.txt']:shutil.copyfile(C/key,cfg/key)
    (lane/'player.lua').write_text(player or (C/'lane/player.lua').read_text())
    (lane/'lab.lua').write_text(lab)
    engine.C=cfg
def lobby(s):
    lab=(C/'lane/lab.lua').read_text()
    if s in [3,4,6]:lab=lab.replace('Tutorial:StartTutorialMode()','-- Standard settings')
    if s in [1,2,4,5,7]:
        lab=lab.replace('if i==5 then','if i=='+str([5,35,500,5,500,150,5,25][s])+' then')
    if s in (5,6,7):
        lab=lab.replace('GameRules:SetPreGameTime(10)','GameRules:SetPreGameTime(4)\n  GameRules:SetHeroSelectionTime(3)')
    return lab
def match(s):
    laboratory(s,lobby(s))
    a,b=['windrunner','void_spirit','nevermore','puck','ember_spirit','windrunner','nevermore','puck'][s],['puck','nevermore','windrunner','void_spirit','nevermore','ember_spirit','void_spirit','windrunner'][s]
    opening=outfit('tango flask quelling_blade circlet faerie_fire')
    skill=dict(windrunner='windrunner_powershot',puck='puck_illusory_orb',ember_spirit='ember_spirit_sleight_of_fist',void_spirit='void_spirit_dissimilate')
    header='local PROFILE='+lua({0:opening,1:dict(opening,skills=[skill[b]] if b in skill else [])})+'\nlocal MATRIX={}\nlocal EXPLORE=false\n'
    src=(HERE/'policies/hl03.lua').read_text()
    src='local nextStudy,studied=.25,false\n'+src.replace('    local modeId=',test+'    local modeId=')
    tag='shopdiag%02d'%s
    ret=engine.play(s,181840+s,a,b,'hl3','hl3',horizon=80,limit=52,tag=tag,program=src,header=header)
    lines=(H/(tag+'.log')).read_text(errors='ignore').splitlines()
    sample=[v[:170] for v in lines if v.startswith(('TEST_SHOP 0','Script Runtime','MID_LIVE','MID_REJECT','LANE_WRONG','Script Compile'))][:6]
    print(s,ret,sample,flush=True)
def probe(fn,count=8):
    with (H/'active').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with cf.ProcessPoolExecutor(count) as pool:list(pool.map(fn,range(count)))
if __name__=='__main__':probe(match)
