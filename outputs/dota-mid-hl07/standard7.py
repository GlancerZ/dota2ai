"""Default for future 1v1 experiments. Keep opening bounties and enforce a single shopper per team."""
from rules7 import *
from run7 import run
def install():
    current=hl.player()
    shopper=shop(current)
    lab=hl.laboratory()
    # Keep normal starting runes intact. Resolve only a visible, already-issued water pickup.
    # The Bot API can map both banks to a bounty or to NW. The initial entity handles
    # are used only by the order adapter. They never enter either network.
    sight=hl.read('sight.lua')
    revised=sight.split('  -- Some tutorial starts')[0]+"""
    do
        local mode=GameRules:GetGameModeEntity()
        mode:SetContextThink('HL7InitialRuneHandles',function()
            local t=GameRules:GetDOTATime(false,false)
            if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS or t<.25 then return .05 end
            assert(t<110)
            for _,u in ipairs(Entities:FindAllByClassname('dota_item_rune')) do
                original7[u:entindex()]=u
            end
        end,.05)
    end
    do
"""+read('watch7.lua')+"\n    end\n"
    lab=sub(lab,sight,revised)
    adapter='local original7={}\n'+sub(hl.observer(),'        local pt=rune:GetAbsOrigin()',"""        if original7[rune:entindex()]==rune then return false end
        local pt=rune:GetAbsOrigin()""")
    assert 'UTIL_Remove' not in lab
    hl.player=lambda:shopper
    hl.laboratory=lambda:lab
    hl.observer=lambda:adapter
def main(tag,model='a03',mode='probe',seed='247180000',offset='0'):
    assert lib.re.fullmatch('[a-z][a-z0-9_]{1,28}',tag)
    check()
    install()
    out=store/tag
    out.mkdir(exist_ok=True,parents=True)
    freeze(out/'rules.json',dumps(dict(stock=config(),keep_original=True,files={k:sha((HERE/k).read_bytes()) for k in ('standard7.py','quota7.lua','rules7.py','watch7.lua','item_rules.json')})))
    run(tag,model,mode,seed,offset)
if __name__=='__main__':main(*sys.argv[1:])
