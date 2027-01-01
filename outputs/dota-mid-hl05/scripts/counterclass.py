"""Use the first actually observed lane rival. No map information or roster lookup."""
from scripts.race import edit
mark='    local fd=visible(foe) and dist(loc,foe:GetLocation()) or 9999\n'
select="""    if cfg.vsShooter and not cfg.foeBand and visible(foe) then
        local aimed=foe:GetAttackRange()>350
        local branch=aimed and cfg.vsShooter or cfg.vsMelee
        for k,v in pairs(branch) do cfg[k]=v end
        cfg.foeBand=aimed and 1 or 0
        if cfg.traceBand then print(fmt('V5_BAND %d %d %d',id,step,cfg.foeBand)) end
    end
"""
def augment(src):
    assert 'cfg.foeBand' not in src and 'cfg.vsMelee' not in src
    assert src.index('local step=')<src.index(mark)
    return edit(src,mark,mark+select)
def test():
    from verify import LuaRuntime
    vm=LuaRuntime()
    vm.execute("""local cfg={poke=1,vsShooter={poke=2,trade=.3},vsMelee={poke=3,trade=.1}}
    local function visible(u) return u and u.seen end
    local function evaluate(foe)
"""+select+"""
    end
    local scratch={seen=false,GetAttackRange=function() error('unseen') end}
    evaluate(scratch)
    assert(not cfg.foeBand and cfg.poke==1)
    local mage={seen=true,GetAttackRange=function()return 530 end}
    local melee={seen=true,GetAttackRange=function()return 150 end}
    evaluate(mage)
    assert(cfg.poke==2 and cfg.trade==.3)
    evaluate(melee)
    assert(cfg.poke==2)
    cfg.foeBand=nil
    evaluate(melee)
    assert(cfg.poke==3 and cfg.foeBand==0)
    evaluate(mage)
    assert(cfg.poke==3)
    """)
