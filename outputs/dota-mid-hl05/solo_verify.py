"""Load an optional private 1v1 host example into the existing isolated SDK harness.
No real client is used. Offline checks ensure enrollment is fail-closed; live diagnostics
use a bot stand-in whose side is deliberately fixed by a separate test driver."""
from hostpack import *
import practice_check
import sys
from contextlib import contextmanager
HOST=HERE/'scripts/solo.lua'
def manifest(name='hl05solo'):
    assert re.fullmatch('[a-z0-9_]+',name)
    return (C/'lane/addoninfo.txt').read_text().replace('"midlab"','"'+name+'"').replace('"MinPlayers" "2"','"MinPlayers" "1"')
def server(bridge,hero):
    assert hero in BOTS
    raw="local practiceHero='"+hero+"'\n"+HOST.read_text()
    lua=raw.replace('function Precache(ctx) end','do\n'+bridge+'\nend\nfunction Precache(ctx) end')
    assert 'DRAFT' not in lua and 'ForceGameStart' not in lua
    LuaRuntime().compile(lua)
    return lua
def offline(profile='trio93'):
    bot,shop,bridge=build(retrieve(profile))
    practice_check.check_guest(bridge)
    for hero in BOTS:
        code=server(bridge,hero)
        vm=LuaRuntime()
        vm.execute("""
DOTA_GAMERULES_STATE_GAME_IN_PROGRESS=5
GameRules={GetGameModeEntity=function()return mode end,State_Get=function()return phase end}
mode={SetContextThink=function(_,k,f,t)callback[k]=f end,SetBotThinkingEnabled=function()end}
setmetatable(GameRules,{__index=function()return function()end end})
local function valid(_,i)return players[i]~=nil end
local function fake(_,i)return players[i].bot end
local function team(_,i)return players[i].team end
local function hero(_,i)return players[i].hero end
local function count(_,t)
  local v=0
  for k,p in pairs(players) do if t==p.team then v=v+1 end end
  return v
end
PlayerResource={IsValidPlayerID=valid,IsFakeClient=fake,GetTeam=team,GetPlayerCountForTeam=count,GetSelectedHeroEntity=hero}
Tutorial={StartTutorialMode=function()end,AddBot=function(_,n,r,k,s)attempts=attempts+1;side=s;selected=n end}
callback={};phase=3;attempts=0;players={}
function print(...)end
""")
        vm.execute(code)
        fn=vm.execute("""
return function(hero)
  Activate();local f=callback.HL05Enroll
  assert(f()>.1 and attempts==0)
  local g=PlayerResource.IsFakeClient
  players[0]={bot=false,team=2}
  PlayerResource.IsFakeClient=nil
  assert(f() and attempts==0)
  PlayerResource.IsFakeClient=g
  players[1]={bot=false,team=3}
  f();assert(attempts==0)
  players[1].bot=true
  f();assert(attempts==0)
  players[0].bot=true;players[1]=nil
  f();assert(attempts==0)
  players[0].bot=false
  f();f();assert(attempts==1 and selected==hero and not side)
  players[0].team=3;players[0].hero={IsNull=function()return false end,GetUnitName=function()return hero end}
  Activate();local h=callback.HL05Enroll
  h();h();assert(attempts==2 and selected~=hero and side)
  phase=5;assert(h()==nil and attempts==2)
end""")
        fn('npc_dota_hero_'+hero)
    assert '"MinPlayers" "1"' in manifest()
    print('Local player safeguards and mirror selection passed for six bot heroes.')
def harness(bridge):
    # Replace only the public seat classifier in the test copy. The actor's DK ownership
    # checks remain unchanged. Test clients are both game-owned bots.
    raw=server(bridge,'windrunner')
    raw=edit(raw,"local practiceHero='windrunner'",'local practiceHero=DRAFT[testSide==2 and 3 or 2][1]')
    raw=edit(raw,'return PlayerResource.IsFakeClient and PlayerResource:IsFakeClient(pid)==false','return PlayerResource:GetTeam(pid)==testSide')
    raw=edit(raw,'function Activate()',"""function Activate()
    local i=0
    local function precheck()
        i=i+1
        if i==2 then Tutorial:AddBot('npc_dota_hero_'..DRAFT[testSide][1],'mid','passive',testSide==2) end
        if i==5 then Tutorial:ForceGameStart() end
        if i==10 then GameRules:SetCreepSpawningEnabled(true) end
        if GameRules:State_Get()==DOTA_GAMERULES_STATE_CUSTOM_GAME_SETUP and i>8 then GameRules:FinishCustomGameSetup() end
        if GameRules:State_Get()<DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return .5 end
    end
    GameRules:GetGameModeEntity():SetContextThink('standin',precheck,.1)""")
    # Choose one standing player via hero names. Games with a DK alternate the bot's seat.
    first="""local HL5_DIAGNOSTIC=true
local testSide=2
if DRAFT[2][1]=='dragon_knight' or DRAFT[2][1]=='puck' or DRAFT[2][1]=='nevermore' then testSide=3 end
"""
    code=first+raw
    LuaRuntime().compile(code)
    return code
@contextmanager
def template(bridge,tag):
    folder=HERE/'interfaces'/tag
    folder.mkdir(exist_ok=True,parents=True)
    env=H/('host_'+tag);lane=env/'lane';lane.mkdir(exist_ok=True,parents=True)
    for n in ['config00.lua','lane/player.lua','lane/hero_selection.lua']:
        if not (env/n).exists():shutil.copyfile(C/n,env/n)
        assert (env/n).read_bytes()==(C/n).read_bytes()
    freeze(lane/'addoninfo.txt',manifest('midlab'))
    test=harness(bridge)
    freeze(lane/'lab.lua',test)
    freeze(folder/'host_test.lua',test)
    freeze(folder/'host.lua',server(bridge,'windrunner'))
    freeze(folder/'driver.lua',bridge)
    freeze(folder/'test_driver.py',Path(__file__).read_text())
    prev=engine.C
    try:
        engine.C=env
        yield
    finally:engine.C=prev
def trial(profile='trio93',tag='solo04',seconds=145,base=205000000):
    assert not (HERE/'interfaces'/tag/'plan.json').exists()
    offline(profile)
    a=retrieve(profile)
    common,shop,bridge=build(a,int(seconds))
    # Cases cover all six enrolled choices and Dragon Knight on both sides.
    matches=[(5,1),(1,5),(2,0),(3,4),(0,4),(1,0),(4,3),(0,1)]
    with template(bridge,tag):
        runs=sdk_trial.diagnostic(common,tag,int(seconds),['shop']*8,matches,int(base))
    active=sum(r['orders']>=2 and r['lh']>=0 and not r['issues'] for r in runs)
    print('Host trial verified',active,'of',len(runs))
    if active==16:
        seen=[]
        for i,(a,b) in enumerate(matches):
            d=events(gzip.decompress((HERE/'interfaces'/tag/(tag+'_'+str(i)+'.gz')).read_bytes()))
            rooms=[(p,info[0]) for (p,k),ls in d.items() if k=='HL_ROOM' for info in ls]
            side=2 if a in (5,3,2) else 3
            hero=BOTS[a if side==2 else b]
            assert rooms==[(side,'npc_dota_hero_'+hero)],rooms
            seen.append(dict(slot=i,seat=side,requested=hero,enrolled=rooms[0][1]))
        assert set(x['requested'] for x in seen)==set(BOTS)
        write_csv(HERE/'interfaces'/tag/'enrollment.csv',seen)
        print('Recorded all six enrolled opponents, exactly one per match.')
    return runs
if __name__=='__main__':
    {'test':offline,'trial':trial}[sys.argv[1]](*sys.argv[2:])
