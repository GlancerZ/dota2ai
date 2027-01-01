"""Separate, diagnostic-only checks of native match options; no gifts or changed player values."""
from probe import *
from arena import lua
from score import write_csv
options=[
    {},
    dict(stock=1),
    dict(courier=True),
    dict(courier=True,check=True),
    dict(tick=True,runes=True),
    dict(courier=True,check=True,tick=True,runes=True,stock=2),
    dict(courier=True,tick=True,runes=True,stock=2),
    dict(courier=True,tick=True,runes=True,stock=1,spawn=True)]
def setup(cfg):
    return '  local rule='+lua(cfg)+'\n'+r"""
  local mode=GameRules:GetGameModeEntity()
  if rule.courier and mode.SetFreeCourierModeEnabled then mode:SetFreeCourierModeEnabled(true) end
  if rule.runes and mode.SetUseDefaultDOTARuneSpawnLogic then mode:SetUseDefaultDOTARuneSpawnLogic(true) end
  if rule.tick and GameRules.SetGoldPerTick and GameRules.SetGoldTickTime then
      GameRules:SetGoldPerTick(1)
      GameRules:SetGoldTickTime(2/3)
  end
  local function initial()
    if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS then return .03 end
    local heroes={PlayerResource:GetSelectedHeroEntity(0),PlayerResource:GetSelectedHeroEntity(1)}
    if not heroes[1] or not heroes[2] then return .03 end
    for p=0,1 do
      local ctrl=PlayerResource:GetPlayer(p)
      local hero=heroes[p+1]
      local side=hero:GetTeamNumber()
      local function count(k)
        if not GameRules.GetItemStockCount then return -1 end
        return GameRules:GetItemStockCount(side,'item_'..k,p)
      end
      print('TEST_INIT '..p..' '..count('tango')..' '..count('flask')..' '..tostring(ctrl and ctrl.CheckForCourierSpawning~=nil))
      if rule.stock and GameRules.IncreaseItemStock then
        for _,item in ipairs({'flask','tango','ward_observer'}) do
          if count(item)==0 then GameRules:IncreaseItemStock(side,'item_'..item,rule.stock,p) end
        end
      end
      local courier
      if ctrl and rule.check and ctrl.CheckForCourierSpawning then
        courier=ctrl:CheckForCourierSpawning(hero)
      elseif ctrl and rule.spawn and ctrl.SpawnCourierAtPosition then
        local own=FindUnitsInRadius(side,hero:GetAbsOrigin(),nil,2400,DOTA_UNIT_TARGET_TEAM_FRIENDLY,
           DOTA_UNIT_TARGET_BASIC,DOTA_UNIT_TARGET_FLAG_INVULNERABLE,FIND_CLOSEST,false)
        local existing=false
        for _,u in ipairs(own) do if u.IsCourier and u:IsCourier() then existing=true end end
        if not existing then courier=ctrl:SpawnCourierAtPosition(hero:GetAbsOrigin()) end
      end
      print('TEST_READY '..p..' '..count('tango')..' '..count('flask')..' '..tostring(courier~=nil))
    end
  end
  mode:SetContextThink('inspectMatchRules',initial,.03)
"""
data=r"""
    local nc=GetNumCouriers and GetNumCouriers() or -1
    local c=nc>0 and GetCourier(0) or nil
    if t>nextStudy then
        nextStudy=nextStudy+10
        local inv={}
        for i=0,16 do
            local u=bot:GetItemInSlot(i)
            if exists(u) then inv[#inv+1]=i..'='..u:GetName()..'/'..u:GetCurrentCharges() end
        end
        print(fmt('TEST_MARKET %d %.4f %d %d %d %d %d %d %d %s',id,t,bot:GetGold(),bot:GetLastHits(),nc,
           exists(c) and GetCourierState(c) or -1,bot:GetStashValue(),GetItemStockCount('item_tango'),GetItemStockCount('item_flask'),table.concat(inv,',')))
        if exists(c) then
            local l=c:GetLocation()
            print(fmt('TEST_SHIP %d %.2f %.0f %.0f',id,t,l.x,l.y))
        end
    end
    if t>=12 and not query then query=t end
    if query and t-query>=8/30 and not bought then
        local b=bot:GetGold()
        local success=bot:ActionImmediate_PurchaseItem('item_branches')
        print('TEST_BUY '..id..' '..b..' '..bot:GetGold()..' '..tostring(success)..' '..bot:GetStashValue())
        bought=t
    end
    if bought and t-bought>.5 and exists(c) and not sent then
        sent=true
        local action=COURIER_ACTION_TAKE_AND_TRANSFER_ITEMS or COURIER_ACTION_TRANSFER_ITEMS
        local ok=action and bot:ActionImmediate_Courier(c,action)
        print('TEST_SENT '..id..' '..tostring(action)..' '..tostring(ok))
    end
"""
def match(i):
    lab=(C/'lane/lab.lua').read_text().replace('  Tutorial:StartTutorialMode()', '  Tutorial:StartTutorialMode()\n'+setup(options[i]))
    laboratory(i,lab)
    opening=outfit('tango flask quelling_blade')
    header='local PROFILE='+lua({0:opening,1:opening})+'\nlocal MATRIX={}\nlocal EXPLORE=false\n'
    base=(HERE/'policies/hl03.lua').read_text()
    base='local nextStudy,query,bought,sent=.1,nil,nil,false\n'+base.replace('    local modeId=',data+'    local modeId=')
    tag='econ%02d'%i
    ret=engine.play(i,488962+i,'windrunner','void_spirit','hl3','hl3',horizon=140,limit=65,tag=tag,program=base,header=header)
    rows=lines(i)
    print(i,ret,[x[:93] for x in rows if x.startswith(('TEST_READY 0','TEST_SENT 0','Script Runtime','TEST_MARKET 0 130.'))],flush=True)
def lines(i):
    f=H/f'econ{i:02}.con'
    if not f.exists():return []
    a=[s.split('[VScript] ',1)[-1] for s in f.read_text(errors='replace').splitlines()]
    return [x for x in a if x.startswith(('TEST_','LANE_','A_BUILD ','Script Runtime','Script Compile'))]
def report():
    data=[dict(slot=i,line=x) for i in range(8) for x in lines(i)]
    if data:write_csv(HERE/'analysis/market.csv',data)
if __name__=='__main__':
    if 'report' not in __import__('sys').argv:probe(match)
    report()
