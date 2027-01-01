from pathlib import Path
def scripts(config,header,base,lab):
    shared=base[base.index('local fmt,abs'):base.index('local function observeBuildings')]
    shared+=base[base.index('local function spell('):base.index('local function candidates(')]
    shared+=base[base.index('local function execute('):base.index('local function endGame(')]
    adapter=Path(__file__).with_name('dragon.lua').read_text().replace('-- INCLUDE_SHARED',shared)
    lab=config+'\n'+header+'\n'+adapter+lab.replace('function Activate()',"""function Activate()
  GameRules:GetGameModeEntity():SetContextThink('dkOrders',runDK,0.01)""")
    shop=base[:base.index('    if role==2 then observeBuildings(team,sec,t) end')]+ 'end\n'
    shop=shop.replace('function Think()',"""function ItemPurchaseThink()
    if DotaTime()<.02 or GetGameState()~=GAME_STATE_GAME_IN_PROGRESS then return end""")
    return lab,config+'\n'+header+'\n'+shop
