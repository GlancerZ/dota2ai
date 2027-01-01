"""Only the same bot API information visible from the lane. Probe resistance on
nearby creeps to explain why spells with identical displayed power differ."""
from scripts.race import edit
marker='                            records[#records+1]=fmt(\'V5_AIM '
probe="""                            local title=v.u.GetUnitName and v.u:GetUnitName() or "unknown"
                            local percent=v.u.GetUnitName and v.u:GetActualIncomingDamage(100,DAMAGE_TYPE_MAGICAL) or 100
                            local banner=v.u.HasModifier and v.u:HasModifier("modifier_creep_flagbearer")
                            local carrier=v.u.HasModifier and v.u:HasModifier("modifier_creep_flagbearer_aura")
                            local icon=v.u.HasModifier and v.u:HasModifier("modifier_creep_flagbearer_bonus")
                            records[#records+1]=fmt('V5_SHIELD %d %d %s %d %.1f %.1f %.1f %d %d %d %s %d %d %.1f',
                                 id,step,shape,v.m.uid,damage,power,percent,bit(banner),bit(carrier),bit(icon),
                                 tostring(title),v.u:GetMaxHealth(),bot:GetLevel(),v.d)
"""
def augment(s):
    return edit(s,marker,probe+marker)
