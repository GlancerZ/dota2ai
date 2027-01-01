"""Export plain Lua for a local practice lobby or dedicated server. No game data or binaries."""
import sys
from arena import *
from integrate import patch
from roster import settings
def bundle(player,seconds=300):
    assert 60<=seconds<=1800
    v=configuration(player['source'])
    fields={h:dict(assign(player,h),collect=False,diagnose=False) for h in BOTS}
    cfg=(C/'config00.lua').read_text().strip()+'\n'+settings()
    # Make the practice controller independent from the training labels and old networks.
    cfg="""local CONFIG={casts={windrunner={'windrunner_windrun','self',630},
void_spirit={'void_spirit_resonant_pulse','self',410}}}
"""+'\n'.join(s for s in cfg.splitlines() if s.startswith('CONFIG.casts.'))
    text=patch((C/'lane/player.lua').read_text(),v)
    def block(a,b):return text[text.index(a):text.index(b,text.index(a)+1)]
    src='''-- Private mid practice. The host must provide the Dota 2 Bot Scripting API.
local TRACE=HL5_DIAGNOSTIC==true
local output=print
local function print(...) if TRACE then output(...) end end
local PROFILE={}
local EXPLORE=false
local MATRIX={}
'''
    src+='local LINEUP='+lua(fields)+'\nlocal LIMIT_SECONDS='+str(int(seconds))+'\n'+cfg+'\n'
    src+=block('local fmt,abs','local function observeBuildings')
    src+=block('local function status(','-- Candidate tokens')
    src+=block('local function spell(','local function candidates(')
    src+=block('local function execute(','-- Both mid bots')
    src+=v+'\n'+(HERE/'scripts'/'portable.lua').read_text()
    assert 'newHybrid' not in src and 'OB_FRAME' not in src and 'PlayerResource' not in src
    return src
def draft(hero='windrunner'):
    assert hero in BOTS
    opts=[hero]+[h for h in BOTS if h!=hero and h!='dragon_knight']
    return """-- The first available name is preferred, then a different hero for no mirrors.
local options="""+lua(opts)+"""
local nextTry=-1e5
function Think()
    if GetGameState()~=GAME_STATE_HERO_SELECTION or DotaTime()<nextTry then return end
    nextTry=DotaTime()+.27
    local players=GetTeamPlayers(GetTeam())
    if #players~=1 then return end
    local p=players[1]
    if not IsPlayerBot(p) or (GetSelectedHeroName(p) or '')~='' then return end
    local used={}
    for _,team in ipairs({2,3}) do
        for _,id in ipairs(GetTeamPlayers(team)) do
            local n=GetSelectedHeroName(id)
            if n then used[n]=true end
        end
    end
    for _,n in ipairs(options) do
        local hero='npc_dota_hero_'..n
        if not used[hero] then SelectHero(p,hero);return end
    end
end
function UpdateLaneAssignments() return {LANE_MID} end
"""
def export(actor,folder,seconds=300,pick='windrunner'):
    dest=Path(folder);dest.mkdir(parents=True,exist_ok=True)
    p=dest/'bots';p.mkdir(exist_ok=True)
    src=bundle(actor,seconds)
    freeze(p/'bot_generic.lua',src)
    freeze(p/'hero_selection.lua',draft(pick))
    freeze(p/'item_purchase_generic.lua','-- The same delayed shopper is called by Think().\nfunction ItemPurchaseThink() end\n')
    freeze(dest/'profile.json',dumps(actor))
    freeze(dest/'policy.lua',configuration(actor['source']))
    meta=dict(sha=sha(src.encode()),source=actor['source'],pick=pick,seconds=seconds,delay_ticks=8,stride=4)
    freeze(dest/'spec.json',dumps(meta))
    return meta
def sanity(actor):
    from verify import LuaRuntime
    vm=LuaRuntime()
    for n in BOTS:
        vm.compile(draft(n))
    src=bundle(actor)
    vm.compile(src)
    vm.execute(src)
    print('Portable actor compiled',len(src),sha(src.encode())[:16])
if __name__=='__main__':
    from champions import retrieve
    sanity(retrieve(sys.argv[1] if len(sys.argv)>1 else 'trio93'))
