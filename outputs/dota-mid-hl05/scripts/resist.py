"""Use the public incoming magic estimate on visible targets only.
The private Dragon Knight adapter reports a unit name but not resistance.
Physical Sleight remains a physical hit. No private opponent state is used."""
from scripts.race import edit
helper="""local function skillPower(bot,id,unit,name,shape,dmg,cfg)
    if shape=='fist' then return dmg end
    if cfg.soulBonus and name=='nevermore' and string.sub(shape,1,4)=='raze' then
        local deaths=GetHeroDeaths and GetHeroDeaths(id) or -1
        if deaths==0 then
            local progress=math.max(0,bot:GetLastHits()+bot:GetDenies())
            dmg=dmg+(cfg.soulBonus or 0)*math.min(progress,cfg.soulLimit or 21)
        end
    end
    if cfg.resistance then
        if name=='dragon_knight' then
            local n=unit.GetUnitName and unit:GetUnitName()
            if n and string.find(n,'_flagbearer',1,true) then
                dmg=.6*dmg
            end
        else
            local real=unit:GetActualIncomingDamage(100,DAMAGE_TYPE_MAGICAL)
            if real and real>5 and real<=210 then dmg=dmg*real*.01 end
        end
    end
    return dmg
end
"""
def augment(src):
    k='                        if cfg.airCredit~=false and ranged and v.m.attempt and t-v.m.attempt<1.80 then'
    q=edit(src,k,'                        dmg=skillPower(bot,id,v.u,name,shape,dmg,cfg)\n'+k)
    # The original Wyrm fallback queried a modifier that never identified the carrier.
    # Only new profiles explicitly enabling the correction are affected.
    old="if cfg.wyrmFlag and u.HasModifier and u:HasModifier('modifier_creep_flagbearer') then unitResist=.60 end"
    if old in q:
        q=edit(q,old,"if cfg.wyrmFlag and u.GetUnitName and string.find(u:GetUnitName() or '', '_flagbearer',1,true) then unitResist=.60 end")
    return helper+q
def test():
    from verify import LuaRuntime
    vm=LuaRuntime()
    vm.execute(helper+"""
        local d=0
        local bot={GetLastHits=function()return 11 end,GetDenies=function()return 6 end}
        GetHeroDeaths=function(id)assert(id==1);return d end
        local u={GetUnitName=function()return 'npc_dota_creep_badguys_flagbearer' end,
            GetActualIncomingDamage=function(self,x) assert(x==100);return 60 end}
        local cfg={soulBonus=2,soulLimit=21,resistance=true}
        assert(math.abs(skillPower(bot,1,u,'nevermore','raze3',150,cfg)-110.4)<.001)
        bot.GetLastHits=function()return 29 end
        assert(math.abs(skillPower(bot,1,u,'nevermore','raze1',150,cfg)-115.2)<.001)
        d=1
        assert(math.abs(skillPower(bot,1,u,'nevermore','raze2',150,cfg)-90)<.001)
        assert(skillPower(bot,1,u,'ember_spirit','fist',70,cfg)==70)
        u.GetActualIncomingDamage=function()error('no bot API')end
        assert(skillPower(bot,1,u,'dragon_knight','breathe',200,cfg)==120)
        u.GetUnitName=nil
        assert(skillPower(bot,1,u,'dragon_knight','breathe',200,cfg)==200)
    """)
