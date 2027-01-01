"""Compile a self-contained private lobby controller. No observer, match file or training
events are consumed. The optional server entry point acts on a bot-owned DK only."""
import engine,sdk_trial
from portable import *
from champions import retrieve
from verify import LuaRuntime
from contextlib import contextmanager
def edit(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def build(a,seconds=300):
    raw=bundle(a,seconds)
    key='    local goal=ready(bot) and target(bot:GetLocation()) or nil'
    bot=edit(raw,key,"    if name=='dragon_knight' then return end\n"+key)
    header=raw[:raw.index('local fmt,abs')]
    shared=raw[raw.index('local fmt,abs'):raw.index('local function status(')]
    shared+=raw[raw.index('local function spell('):raw.index('-- Single local mid player.')]
    proxy=(HERE/'dragon.lua').read_text()
    src=edit(proxy,'-- INCLUDE_SHARED',shared)
    src=edit(src,"""        pid=DRAFT[2][1]=='dragon_knight' and 0 or 1
        dk=PlayerResource:GetSelectedHeroEntity(pid)
        if not dk then return 0 end
        assert(dk:GetUnitName()=='npc_dota_hero_dragon_knight')""","""        if GameRules:GetDOTATime(false,false)>1.2 then return nil end
        if not PlayerResource.IsFakeClient then return nil end
        for candidate=0,23 do
            if PlayerResource:IsValidPlayerID(candidate) and PlayerResource:IsFakeClient(candidate) then
                local unit=PlayerResource:GetSelectedHeroEntity(candidate)
                if unit and not unit:IsNull() and unit:GetUnitName()=='npc_dota_hero_dragon_knight' then
                    pid=candidate;dk=unit;break
                end
            end
        end
        if not dk then return .03 end
        PROFILE[pid]=LINEUP.dragon_knight""")
    src=edit(src,'    local t=GameTime()-start',"""    if not PlayerResource:IsFakeClient(pid) or dk:IsNull() or dk~=PlayerResource:GetSelectedHeroEntity(pid) then return nil end
    local t=GameTime()-start""")
    src=edit(src,'CONFIG.horizon','LIMIT_SECONDS')
    bridge=header+src+"""
local enabled=false
function HL05RegisterDragon()
    if enabled then return end
    enabled=true
    GameRules:GetGameModeEntity():SetContextThink('HL05DragonPractice',runDK,0.01)
end
"""
    # A dedicated bot shopping callback is required by this hero in the 7031 lab.
    shop=bot+'\nItemPurchaseThink=Think\nThink=nil\n'
    assert 'DRAFT' not in bridge and 'OB_FRAME' not in bridge and 'OB_DAMAGE' not in bridge
    vm=LuaRuntime()
    for x in [bot,shop,bridge]:vm.compile(x)
    return bot,shop,bridge
def package(a,root,seconds=300,pick='windrunner'):
    folder=Path(root);p=folder/'scripts/vscripts';b=p/'bots'
    b.mkdir(parents=True,exist_ok=True)
    script,shop,bridge=build(a,seconds)
    contents={'hero_selection.lua':draft(pick),'bot_generic.lua':script,
              'item_purchase_generic.lua':'-- The same delayed shopper is called by Think().\nfunction ItemPurchaseThink() end\n',
              'item_purchase_dragon_knight.lua':shop,'bot_dragon_knight.lua':'function Think() end'}
    for key,value in contents.items():freeze(b/key,value)
    freeze(p/'mid_practice_dragon.lua',bridge)
    freeze(folder/'profile.json',dumps(a))
    manifest={'name':'Private mid','seconds':seconds,'ticks':4,'delay':8,'hero':pick,
              'controller':sha(configuration(a['source']).encode()),
              'digest':{str(f.relative_to(folder)):sha(f.read_bytes()) for f in sorted(p.rglob('*.lua'))}}
    freeze(folder/'spec.json',dumps(manifest))
    return manifest
@contextmanager
def test_template(bridge,key):
    folder=HERE/'interfaces'/key
    folder.mkdir(exist_ok=True,parents=True)
    env=H/('test_'+key);lane=env/'lane';lane.mkdir(exist_ok=True,parents=True)
    for n in ['config00.lua','lane/addoninfo.txt','lane/player.lua','lane/hero_selection.lua']:
        if not (env/n).exists():shutil.copyfile(C/n,env/n)
        assert (env/n).read_bytes()==(C/n).read_bytes()
    # Include the same module text inline. The lab provides the two seats and
    # spawns, and an independent observer checks issued creep orders.
    lab=edit((C/'lane/lab.lua').read_text(),'function Activate()',"""function Activate()
  HL05RegisterDragon()""")
    freeze(lane/'lab.lua','do\nlocal HL5_DIAGNOSTIC=true\n'+bridge+'\nend\n'+lab)
    freeze(folder/'driver.lua',bridge)
    freeze(folder/'launcher.py',Path(__file__).read_text())
    previous=engine.C
    try:
        engine.C=env
        yield
    finally:engine.C=previous
def test(a,tag='sdk3',seconds=154,base=96231000):
    common,shop,bridge=build(a,seconds)
    lineup=[(0,5),(5,1),(2,5),(5,3),(4,5),(5,0),(3,2),(1,4)]
    with test_template(bridge,tag):
        runs=sdk_trial.diagnostic(common,tag,seconds,['shop']*8,lineup,base)
    active=sum(r['orders']>=2 and r['lh']>=0 and not r['issues'] for r in runs)
    print('Verified active seats',active,'/',len(runs),flush=True)
    return runs
if __name__=='__main__':
    if sys.argv[1]=='validate':
        a=retrieve('trio93');bot,shop,bridge=build(a)
        print('Compiled',len(bot),len(shop),len(bridge))
    if sys.argv[1]=='test':test(retrieve('trio93'))
