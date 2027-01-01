"""Find a symmetric way to enable native courier collection and passive income.
Run only in the disposable lab slots, leaving Steam's bot directory untouched.
"""
from market import data,probe,laboratory,engine,write_csv,lua,H,HERE,C,outfit
from contextlib import contextmanager
import sys
custom=[
    {'pre':1,'generic':1},
    {'pre':1,'specific':1},
    {'pre':1,'specific':1,'generic':1,'swap':1},
    {'late':1,'generic':1,'check':1},
    {'late':1,'specific':1,'generic':1,'spawn':1},
    {'late':1,'generic':1,'spawn':1,'swap':1},
    {'generic':1,'spawn':1},
    {'pre':1,'reassert':1,'specific':1,'generic':1}]
def setup(cfg):
    return '  local opts='+lua(cfg)+'\n'+r"""
  local mode=GameRules:GetGameModeEntity()
  local function passive()
      if GameRules.SetGoldPerTick then GameRules:SetGoldPerTick(1) end
      if GameRules.SetGoldTickTime then GameRules:SetGoldTickTime(2/3) end
  end
  if opts.pre then mode:SetFreeCourierModeEnabled(true) end
  if mode.SetUseDefaultDOTARuneSpawnLogic then mode:SetUseDefaultDOTARuneSpawnLogic(true) end
  passive()
  local initial=false
  local marker=0
  mode:SetContextThink('econ2Gates',function()
    if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return .03 end
    local t=GameRules:GetDOTATime(false,false)
    if t<.42 then return .03 end
    if not initial then
      if opts.late then mode:SetFreeCourierModeEnabled(true) end
      passive()
      initial=true
    end
    if t<marker then return .25 end
    for p=0,1 do
      local player=PlayerResource:GetPlayer(p)
      local hero=PlayerResource:GetSelectedHeroEntity(p)
      if player and hero then
        local team=hero:GetTeamNumber()
        local function n(k,j)
          return GameRules:GetItemStockCount(team,'item_'..k,j)
        end
        local function has()
          local own=FindUnitsInRadius(team,hero:GetAbsOrigin(),nil,30000,DOTA_UNIT_TARGET_TEAM_FRIENDLY,
             DOTA_UNIT_TARGET_BASIC,DOTA_UNIT_TARGET_FLAG_INVULNERABLE,FIND_CLOSEST,false)
          for _,u in ipairs(own) do if u.IsCourier and u:IsCourier() then return true end end
          return false
        end
        if marker==0 then
          if opts.check and not has() then player:CheckForCourierSpawning(hero) end
          if opts.spawn and not has() then player:SpawnCourierAtPosition(hero:GetAbsOrigin()) end
        end
        if marker==0 or marker==5 then
          for _,k in ipairs({'tango','flask','ward_observer'}) do
             if n(k,p)==0 then GameRules:IncreaseItemStock(team,'item_'..k,2,p) end
             if n(k,-1)==0 then GameRules:IncreaseItemStock(team,'item_'..k,2,-1) end
          end
        end
        if p==0 and GameRules.GetNextRuneSpawnTime then print('TEST_RUNECLOCK '..t..' '..tostring(GameRules:GetNextRuneSpawnTime())) end
        print('TEST_RULE '..p..' '..t..' '..n('tango',p)..' '..n('flask',p)..' '..n('tango',-1)..' '..n('flask',-1)..' '..tostring(has()))
        if opts.reassert then passive() end
      end
    end
    marker=marker+5
    if marker<=20 then return .5 end
  end,.03)
"""
@contextmanager
def override(slot,cfg,heroes):
    g=H/f'slot{slot}/game'
    assets=[]
    try:
        for f in [g/'dota/scripts/vscripts/bots',g/'dota_addons/midlab/scripts/vscripts/bots']:
            names=[]
            if cfg.get('generic'):names.append('generic')
            if cfg.get('specific'):names+=list(heroes)
            for n in names:
                p=f/('item_purchase_'+n+'.lua')
                assert not p.exists() and not p.is_symlink() and p.parent.resolve().is_relative_to(H)
                p.write_text("function ItemPurchaseThink() end\n")
                assets.append(p)
        yield
    finally:
        for p in assets:p.unlink(missing_ok=True)
def run(i):
    cfg=custom[i]
    a,b=('void_spirit','windrunner') if cfg.get('swap') else ('windrunner','void_spirit')
    lab=(C/'lane/lab.lua').read_text().replace('  Tutorial:StartTutorialMode()', '  Tutorial:StartTutorialMode()\n'+setup(cfg))
    laboratory(i,lab)
    opening=outfit('quelling_blade circlet tango flask')
    header='local PROFILE='+lua({0:opening,1:opening})+'\nlocal MATRIX={}\nlocal EXPLORE=false\n'
    q=(HERE/'policies/hl03.lua').read_text()
    src='local nextStudy,query,bought,sent,extra=.1,nil,nil,false,false\n'+q.replace('    local modeId=',data+"""
    if t>119 and t<145 and math.floor(t*7.5+.5)%30==0 and GetRuneStatus and GetRuneSpawnLocation then
        for _,k in ipairs({RUNE_POWERUP_1,RUNE_POWERUP_2}) do
            local l=GetRuneSpawnLocation(k)
            if l then
               print(fmt('TEST_RIVER %d %.2f %d %.0f %.0f %s',id,t,k,l.x,l.y,tostring(GetRuneStatus(k))))
            end
        end
    end
    if t>=8 and not extra then
        extra=true
        local b=bot:GetGold()
        local success=bot:ActionImmediate_PurchaseItem('item_tango')
        print('TEST_REFILL '..id..' '..b..' '..bot:GetGold()..' '..tostring(success))
    end
    local modeId=""")
    tag='auditshop%02d'%i
    with override(i,cfg,(a,b)):
        ret=engine.play(i,489110+i,a,b,'hl3','hl3',horizon=148,limit=69,tag=tag,program=src,header=header)
    r=lines(i)
    print(i,ret,[x[12:47] for x in r if x.startswith(('TEST_MARKET 0 0.','TEST_MARKET 1 0.','TEST_MARKET 0 50.','TEST_MARKET 1 50.','Script Runtime'))],flush=True)
def lines(i):
    f=H/f'auditshop{i:02}.con'
    if not f.exists():return []
    a=[s.split('[VScript] ',1)[-1] for s in f.read_text(errors='replace').splitlines()]
    return [x for x in a if x.startswith(('TEST_','LANE_','A_BUILD ','A_STATUS 0 0 ','A_STATUS 1 0 ','Script Runtime','Script Compile'))]
def report():
    rows=[dict(slot=i,line=x) for i in range(8) for x in lines(i)]
    if rows:write_csv(HERE/'analysis/market2.csv',rows)
if __name__=='__main__':
    if 'report' not in sys.argv:probe(run)
    report()
