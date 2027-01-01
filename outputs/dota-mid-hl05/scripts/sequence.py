"""Applied only to central targets. Far targets and all unrelated spells keep
the existing release model. A later delayed instruction is still required."""
from scripts.race import edit
def augment(s,predictor):
    assert 'local function slashDelay(' in predictor
    marker='                        if fit[3]>0 then dt=dt+max(0,v.d-fit[2])/fit[3] end'
    patch="""                        if cfg.slashClock and shape=='fist' and distance<77 then
                            local shifted=slashDelay(distance,v.d,hit)
                            dt=dt+cfg.slashClock*(shifted-fit[1])
                        end
"""
    return predictor+'\n'+edit(s,marker,patch+marker)
