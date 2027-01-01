"""Disable an order only when the target is very unlikely to survive to impact.
Holding an attack never bypasses the normal four-tick choice or delayed queue."""
from scripts.race import edit
def augment(s):
    marker='        if k==6 and soon<(cfg.reserve or .93) then return end'
    return edit(s,marker,marker+"""
        if cfg.saveAttack then
            local threshold=k==5 and (cfg.saveFarm or .84) or (cfg.saveDeny or .78)
            local improbable=gone>=threshold and hit0<(cfg.saveChance or .18)
            if improbable then
                if cfg.collect and (not m.saved or t-m.saved>.46) then
                    print(fmt('V5_SAVED %d %d %d %d %.3f %.3f %.2f %.0f %.2f',id,step,k,m.uid,gone,hit0,eta,d,soon))
                    m.saved=t
                end
                return
            end
        end""")
