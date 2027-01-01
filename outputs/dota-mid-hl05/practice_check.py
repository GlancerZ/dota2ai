"""Explicit five-minute private practice smoke test and safety checks.
Only the play action launches the private engine. The offline checks use Lua 5.1.
"""
import sys
import deliver
from hostpack import *
from statistics import mean
def check_guest(bridge):
    # Existing human DK, empty slot, unrelated fake client, missing IsFakeClient,
    # late initialization and reassignment before the first order.
    vm=LuaRuntime()
    vm.execute('''
DOTA_GAMERULES_STATE_GAME_IN_PROGRESS=7
state=7
stamp=0; selected=nil; fake=false; now=0; calls=0; register=0
local gm={SetContextThink=function(_,label,fn,sec) callback=fn;register=register+1 end}
GameRules={
  GetDOTATime=function()return stamp end,
  GetGameTime=function()return now end,
  State_Get=function()return state end,
  GetGameModeEntity=function()return gm end
}
local function isFake(p,id)return id==1 and fake end
known=isFake
PlayerResource={
  IsValidPlayerID=function(_,id)return id==1 end,IsFakeClient=isFake,
  GetSelectedHeroEntity=function(_,id) if id==1 then return selected end end
}
function ExecuteOrderFromTable(...) calls=calls+1;error("reject unauthorized order") end
dkStub={GetUnitName=function()return 'npc_dota_hero_dragon_knight' end,
 IsNull=function()return false end,GetTeamNumber=function()return 3 end,
 GetAbsOrigin=function()return {x=0,y=0,z=0} end,IsAlive=function()error('unexpected evaluation')end}
other={GetUnitName=function()return 'npc_dota_hero_puck' end, IsNull=function()return false end}
''')
    vm.execute(bridge)
    vm.execute('''
HL05RegisterDragon()
HL05RegisterDragon()
assert(register==1)
selected=dkStub;fake=false
assert(callback()==.03)
PlayerResource.IsFakeClient=nil
assert(callback()==nil)
PlayerResource.IsFakeClient=known
fake=true;selected=nil
assert(callback()==.03)
selected=other
assert(callback()==.03)
selected=dkStub;stamp=2
assert(callback()==nil)
stamp=0;local was=PlayerResource.IsFakeClient
local counter=0
PlayerResource.IsFakeClient=function(_,i)counter=counter+1;return counter==1 end
assert(callback()==nil)
PlayerResource.IsFakeClient=was
selected=other
assert(callback()==nil)
assert(calls==0)
''')
def check_pick():
    for hero in BOTS:
        vm=LuaRuntime()
        vm.execute('''
LANE_MID=2;GAME_STATE_HERO_SELECTION=0
function GetGameState()return 0 end
function GetTeam()return 3 end
function GetTeamPlayers(t)return {t} end
function IsPlayerBot(i)return i==3 and fake end
function GetSelectedHeroName(i)return i==2 and enemy or own end
function DotaTime()return t end
function SelectHero(i,h)assert(i==3);pick=h end
''')
        vm.execute(draft(hero))
        f=vm.execute('''
return function(h)
    own='';enemy='';fake=false;t=-70;Think();assert(not pick)
    t=-69;fake=true;own=h;Think();assert(not pick)
    t=-68;own='';Think();assert(pick==h);pick=nil;enemy=h
    t=-67;Think();assert(pick~=h and pick~=nil)
    pick=nil;t=-66;GetTeamPlayers=function(i)return {0,1} end
    Think();assert(not pick and UpdateLaneAssignments()[1]==LANE_MID)
end''')
        f('npc_dota_hero_'+hero)
def offline(profile):
    bot,shop,bridge=build(retrieve(profile),300)
    check_guest(bridge)
    check_pick()
    print('Lua 5.1 safety tests OK. Six draft preferences, no human order, no duplicate registration.',flush=True)
def play(profile,tag,seed,package_name=None):
    assert re.fullmatch('[a-z0-9_]{2,24}',tag)
    folder=HERE/'interfaces'/tag
    assert not folder.exists(), 'use a fresh interface label'
    offline(profile)
    data=test(retrieve(profile),tag,300,int(seed))
    assert len(data)==16 and all(r['orders']>=2 and r['lh']>0 and not r['script_errors'] and not r['issues'] for r in data)
    print('interface mean LH',round(mean(r['lh'] for r in data),2))
    if package_name:deliver.build_archive(profile,tag,package_name)
if __name__=='__main__':
    {'test':offline,'play':play}[sys.argv[1]](*sys.argv[2:])
