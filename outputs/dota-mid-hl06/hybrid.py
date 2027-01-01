from arena6 import *
def read(n):return (HERE/n).read_text()
def temporal():
    return sub(read('temporal.lua'),'__WEIGHTS__',lua(json.loads(read('temporal.json'))))
def policy():
    src=configuration(retrieve('trio93')['source'])
    src=sub(src,'local lastMode=0','local lastMode=0\n'+temporal()+'\n'+read('mind.lua'))
    src=sub(src,'    if not bot:IsAlive() or gap then memo={}', '    if not bot:IsAlive() or gap then plan.trail={};plan.trip=nil;plan.commit=nil;memo={}')
    src=sub(src,"        print(fmt('V5_ZONE", """        inspectLane(id,step,cfg,hp,#enemy,#own,fd,loc,unsafe(loc),threatened,pokeZone,friend,front,targetMe,nearTower,tanking,recover)
        print(fmt('V5_ZONE""")
    src=sub(src,"    local missing=bot:GetMaxHealth()-bot:GetHealth()", """    if not recover then
        local mk,mv=field(bot,id,t,step,cfg,loc,foe,fd,hp,unsafe,best,soon,range,ms,walk,hit,inventory,spend)
        if mk==0 then return end
        if mk then return mk,mv end
    end
    local missing=bot:GetMaxHealth()-bot:GetHealth()""")
    src=sub(src,"score=(cfg.poke or .49)","score=(cfg.poke or .49)+(plan.mode=='press' and .18 or plan.mode=='guard' and -.15 or 0)")
    src=sub(src,"return 9,{ability=arm,mode=method,goal=dest}","return 9,{ability=arm,mode=method,goal=dest,raze=name=='nevermore' and bot:GetFacing() or nil}")
    src=sub(src,"return 9,{u=foe,goal=dest,ability=a,mode=style}","return 9,{u=foe,goal=dest,ability=a,mode=style,raze=name=='nevermore' and bot:GetFacing() or nil}")
    return src
def player():
    s=(basis/'player.lua').read_text()
    s=sub(s,'if cost and cost>0 and bot:GetGold()>=cost then q=',"if cost and (cost>0 or name=='item_ward_observer') and bot:GetGold()>=cost then q=")
    s=sub(s,'                    bot:ActionImmediate_PurchaseItem(item.name)\n                    which=which+1',"""                    local result=bot:ActionImmediate_PurchaseItem(item.name)
                    ok=(item.cost>0 and before-bot:GetGold()==item.cost) or (item.cost==0 and result==-1)
                    if ok then which=which+1 else
                        print(fmt('V5_FAIL %d %.5f %s %s',id,t,item.name,tostring(result)))
                        if t>2 then which=which+1 end
                    end""")
    s=sub(s,'    local duplicate=false',"""    if valid and a.raze then
        local delta=abs((bot:GetFacing()-a.raze+180)%360-180)
        if delta>17 then
            valid=false
            print(fmt('V5_ABORT %d %.6f %.2f',id,t,delta))
        end
    end
    local duplicate=false""")
    s=sub(s,"if valid and previous and previous.kind==kind then","if valid and previous and previous.kind==kind and not a.rune and not previous.request.rune then")
    return s
def laboratory():
    return sub((basis/'lab.lua').read_text(),'function Activate()','function Activate()\n'+read('sight.lua'))
def dkbridge():
    original_scripts=getattr(dragon,'_hl06base',dragon.scripts)
    dragon._hl06base=original_scripts
    def scripts(*args):
        lab,shop=original_scripts(*args)
        return sub(lab,'function U:GetFacing()',read('dragon6.lua')+'\nfunction U:GetFacing()'),shop
    dragon.scripts=scripts
def deploy(n,version):
    kv=read('npc_abilities_override.txt')
    for j in range(n):
        f=TEMP/('slot'+str(j))/'game/dota_addons/midlab/scripts/npc'
        assert f.resolve().is_relative_to(TEMP.resolve())
        f.mkdir(exist_ok=True,parents=True)
        custom=f/'npc_items_custom.txt'
        if custom.exists():
            assert 'item_ward_observer' in custom.read_text() and 'item_flask' in custom.read_text()
            custom.unlink()
        (f/'npc_abilities_override.txt').write_text(kv)
    stage(player(),laboratory(),'hl06_'+version)
    engine.HERE=engine.C
    (engine.HERE/'observer.lua').write_text(observer())
def actor(net,bank):
    p=retrieve('trio93')
    p['config'].update(neural=net,bank=bank,vision=True,river=True,
        opening=['item_ward_observer','item_ward_sentry','item_quelling_blade','item_circlet','item_branches'],
        delivery=['item_bottle','item_boots','item_gloves'])
    for i,h in enumerate(BOTS):p['heroes'][h]['heroIndex']=i+1
    return p
def test():
    import numpy as np
    if (TEMP/'parity.npz').exists():
        d=np.load(TEMP/'parity.npz')
        vm=LuaRuntime()
        fn=vm.execute(temporal()+'\nreturn predict')
        result=np.array([list(fn(vm.table_from(x.tolist(),recursive=True)).values()) for x in d['x']])
        err=np.max(np.abs(result-d['p'])); print('Lua/PyTorch parity',len(result),err);assert err<1e-5
    dkbridge()
    a=actor(True,0)
    h,s=common_header(*fixture(BOTS[0],BOTS[5],'a','a',1)['sides'],{'a':a},policy())
    validate(player(),laboratory(),h,s)
    print('Compiled both Lua paths')
if __name__=='__main__':test()

def observer():
    return read('pickup.lua')+'\n'+sub((OLD/'observer.lua').read_text(),'    local function orders(_,e)', '''
    local function orders(_,e)
        if not repairPickup(e) then return false end
        if e.units and (e.order_type==DOTA_UNIT_ORDER_PICKUP_RUNE or e.order_type==DOTA_UNIT_ORDER_ATTACK_TARGET) then
            local u=get(e.entindex_target)
            local p=player(get(e.units['0']))
            if p>=0 and u and not u:IsNull() then
                if e.order_type==DOTA_UNIT_ORDER_PICKUP_RUNE then
                    local at=u:GetAbsOrigin()
                    log('OB_RUNE_ORDER %d %.5f %d %.1f %.1f',p,clock(),e.entindex_target,at.x,at.y)
                elseif u.GetUnitName and string.find(u:GetUnitName(),'_wards',1,true) then
                    log('OB_WARD_ORDER %d %.5f %d',p,clock(),e.entindex_target)
                end
            end
        end''')
