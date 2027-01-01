"""Additional prospective quality rules, before trial2 or later. Original games are retained."""
from pathlib import Path
d=Path(__file__).resolve().parent.parent
def edit(path,x,y):
    q=d/path;s=q.read_text()
    if y in s:return
    assert s.count(x)==1,x
    q.write_text(s.replace(x,y))
edit('score.py',"        spent=0;items=[]","""        before0=next((int(x[5]) for x in d[p,'A_BUILD']),-1)
        # Rare races allow default shop code to buy a 500-gold item before first Think().
        # Reject both sides if the scripted controller did not start from exactly 600.
        if int(s[0][9])!=600 or before0!=600:reasons.append('starting_gold'+str(p))
        spent=0;items=[]""")
edit('score.py',"steps=len(s),min_delay=", "initial_gold=int(s[0][9]),first_order_gold=before0,steps=len(s),min_delay=")
edit('observer.lua','    gm:SetDamageFilter(damage,gm)',"""    ListenToGameEvent('dota_player_used_ability',function(e)
        if e.PlayerID and e.abilityname then
            log('OB_CAST %d %.5f %s',e.PlayerID,clock(),e.abilityname)
        end
    end,nil)
    gm:SetDamageFilter(damage,gm)""")
edit('observer.lua','        if creep(v) then',"""        local caster=get(e.entindex_attacker_const)
        local inf=get(e.entindex_inflictor_const)
        if player(caster)>=0 and inf and inf.GetAbilityName and (creep(v) or player(v)>=0) then
            log('OB_SPELL %d %.5f %d %d %d %.2f %s',player(caster),clock(),v:entindex(),player(v),v:GetHealth(),e.damage,inf:GetAbilityName())
        end
        if creep(v) then""")
