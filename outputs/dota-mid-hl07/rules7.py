"""Numeric team quotas from the installed VPK. The custom 1v1 room has one buying VM per team."""
from base7 import *
from run7 import build
def config():
    items=json.loads(read('item_rules.json'))
    stock={}
    for key,v in items.items():
        if key=='item_ward_dispenser':continue
        dt=float(v['ItemStockTime'])
        stock[key]=dict(have=int(v['ItemStockInitial']),cap=int(v['ItemStockMax']),interval=dt,
                        price=int(v['ItemCost']),next=dt)
    return stock
def limiter():
    return sub(read('quota7.lua'),'__RULES__',lua(config()))
def shop(original):
    base=sub(original,'local status=bot:ActionImmediate_PurchaseItem(a.name)','local status=stock7(bot,a.name,t,id)')
    base=sub(base,'local result=bot:ActionImmediate_PurchaseItem(item.name)','local result=stock7(bot,item.name,t,id)')
    assert ':ActionImmediate_PurchaseItem(' not in base
    return limiter()+'\n'+base
def check():
    vm=LuaRuntime()
    gas=vm.execute("local function print()end\n"+limiter()+"""
    local bot={calls=0,GetGold=function()return 600 end,ActionImmediate_PurchaseItem=function(self,k) self.calls=self.calls+1;return -1 end}
    return function(key,t) local v=stock7(bot,key,t,0);return v,bot.calls end
    """)
    for k,s in config().items():
        for i in range(s['have']):assert gas(k,0)[0]==-1
        code,n=gas(k,0);assert code==82 and gas(k,s['interval']-.01)==(82,n)
        assert gas(k,s['interval'])==(-1,n+1)
        assert gas(k,s['interval'])==(82,n+1)
        for j in range(s['cap']):assert gas(k,2000)[0]==-1
        assert gas(k,2000)[0]==82 and gas(k,2000+s['interval']-.01)[0]==82
        assert gas(k,2000+s['interval'])[0]==-1
    print('Stock tests passed')
def run_checks(tag):
    check()
    assert lib.re.fullmatch('[a-z][a-z0-9_]{1,28}',tag)
    w,actors,prog=build('a03')
    for k in actors:
        actors[k]['config'].update(vision=k.endswith('0'),river=False)
    actors['new1']['config'].update(vision=True,river=True)
    actors['new0']['config'].update(vision=True,river=True)
    lab=sub(hl.laboratory(),'function Activate()','function Activate()\n  do\n'+read('watch7.lua')+'\n  end')
    lab=sub(lab,'      if cleared or timestamp()>100 then return end',"""      if DRAFT[2][1]=='windrunner' then return end
      if cleared or timestamp()>100 then return end""")
    # One game retains native opening bounties. One uses the 90 s lab cleanup.
    # Nobody picks up water in either. Third is an untouched 5-minute policy test with quotas.
    cases=[fixture(BOTS[0],BOTS[3],'old0','old1',247150001,seconds=510),
           fixture(BOTS[2],BOTS[4],'old0','old1',247150002,seconds=510),
           fixture(BOTS[1],BOTS[5],'new0','new1',247150003,seconds=300)]
    player=shop(hl.player())
    lib.validate(player,lab,*lib.common_header(*cases[-1]['sides'],actors,prog))
    out=HERE/'validation'/tag
    with lib.active(len(cases)):
        out.mkdir(exist_ok=False,parents=True)
        hl.deploy(len(cases),tag)
        (lib.engine.C/'lane/player.lua').write_text(player)
        (lib.engine.C/'lane/lab.lua').write_text(lab)
        (out/'config.json').write_text(dumps(dict(cases=cases,actors=actors,config=config(),player=sha(player.encode()),lab=sha(lab.encode()))))
        def run(i):
            key=f'{tag}-{i:04}'
            raw,wall=lib.play(i,cases[i],actors,prog,key)
            (out/(key+'.gz')).write_bytes(gzip.compress(raw,mtime=0))
            lines=[r for r in raw.decode().splitlines() if r.startswith(('OB_TOTAL ','OB_EXPIRE ','OB_PLANT ','OB_REMOVE ','OB_RESET ','OB_GRAB ','V5_STOCK ','V5_LIMIT '))]
            (out/(key+'.txt')).write_text('\n'.join(lines)+'\n')
            print(key,round(wall,1),len(lines))
        with ThreadPoolExecutor(3) as pool:list(pool.map(run,range(3)))
if __name__=='__main__':
    if len(sys.argv)>1:run_checks(sys.argv[1])
    else:check()
