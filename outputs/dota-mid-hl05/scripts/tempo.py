"""Replace learned score tables and retire the lowest-value missed windows."""
from pathlib import Path
d=Path(__file__).resolve().parent.parent
def generate(child='v6',parent='v5',table='timing2'):
    root=d/'policies';s=(root/(parent+'.lua')).read_text()
    def edit(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    current=(root/(table+'.lua')).read_text()
    future=(root/(table+'wait.lua')).read_text()
    edit((root/'timing1.lua').read_text(),current+'\nlocal followUp\ndo\n'+future+'\nfollowUp=timing\nend\n')
    edit('and (z>-.62 or not focus) then', 'and (z>(cfg.focusGate or -.14) or not focus and z>-.48) then')
    key='        local gone,hit0,early=timing(features(h,dmg,eta,pre,predicted,post,slope,air,first,n,risk,extra,ranged,k,p.z-loc.z,d))'
    edit(key,'''        local x=features(h,dmg,eta,pre,predicted,post,slope,air,first,n,risk,extra,ranged,k,p.z-loc.z,d)
        local gone,hit0,early=timing(x)
        -- Avoid requesting a second attack into an already doomed minion.
        if gone>(cfg.abort or .805) and hit0<(cfg.floor or .155) then
            if cfg.collect then print(fmt('V5_SKIP %d %d %d %d %.3f %.3f',id,step,kind,m.uid,hit0,gone)) end
            if u==focus and soon<0 then soon=1.18 end
            return
        end''')
    key='        -- A last hit consumes the next attack cycle.'
    edit(key,'''        local g1,h1,e1=followUp(x)
        local mix=cfg.look or .36
        gone1=gone1*(1-mix)+g1*mix
        hit1=hit1*(1-mix)+h1*mix
        early1=early1*(1-mix)+e1*mix
        -- A last hit consumes the next attack cycle.''')
    edit('local urgency=(cfg.pressure or .20)*risk','local urgency=(cfg.pressure or .20)*risk')
    edit('        local likely=early<=threshold or (z<=.89 and early<.52)',
         '''        local likely=early<=threshold or (z<=(cfg.sure or .89) and early<(cfg.relax or .52)) or hit0>(cfg.strike or .72)''')
    edit('        if k==6 and soon<(cfg.reserve or .93) then return end',
         '        if k==6 and soon<(cfg.reserve or .93) and hit0<(cfg.steal or .84) then return end')
    edit('        if k==5 and u:GetAttackRange()>320 then rank=rank+.13 end', '''        if k==5 and u:GetAttackRange()>320 then rank=rank+(cfg.extraValue or .15) end''')
    (root/(child+'.lua')).write_text(s)
if __name__=='__main__':generate()
