"""Use approaching allied deny windows for positioning and trades.
Additional Ember burn forecast is independently switchable.
"""
from pathlib import Path
d=Path(__file__).resolve().parent.parent/'policies'
def generate(child='v8',parent='v7',burn=True,guard=True):
    s=(d/(parent+'.lua')).read_text()
    def edit(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    if burn:
        edit('    -- Roll forward the visible attack clocks.',"""    local heat,fireRange,innate=0,0,0
    if name=='ember_spirit' and cfg.burn~=false then
        local fire=bot:GetAbilityByName('ember_spirit_flame_guard')
        if exists(fire) and fire:GetLevel()>=1 and bot:HasModifier('modifier_ember_spirit_flame_guard') then
            heat=fire:GetSpecialValueInt('damage_per_second')
            fireRange=fire:GetSpecialValueInt('radius')
        end
        local aura=bot:GetAbilityByName('ember_spirit_immolation')
        if exists(aura) and aura:GetLevel()>=1 then innate=aura:GetSpecialValueInt('damage') end
    end
    -- Roll forward the visible attack clocks.""")
        edit('        return loss,before,after,soonest,attackers,air,more,airLate',"""        if sources==own and (heat>0 or innate>0) then
            local r=dist(loc,u:GetLocation())
            local dot=(r<fireRange-12 and heat or 0)+(r<195 and innate or 0)
            if dot>0 then
                local rate=(cfg.embers or .85)*u:GetActualIncomingDamage(dot,DAMAGE_TYPE_MAGICAL)
                loss=loss+eta*rate;before=before+max(0,eta-4/30)*rate
                after=after+(eta+4/30)*rate;more=more+(eta+8/30)*rate
            end
        end
        return loss,before,after,soonest,attackers,air,more,airLate""")
    if guard:
        edit('    local threats=bot:GetNearbyTowers',"""    local intercept,deadline,interceptValue=nil,999,-1e4
    local threats=bot:GetNearbyTowers""")
        key='        if not ok or (extra>0 and unsafe(p)) then return end'
        edit(key,"""        if k==6 and cfg.denyPlan~=false and d<(ranged and 960 or 672) and not unsafe(p)
            and z>.04 and not (m.attempt and t-m.attempt<1.05) and (n>0 or slope>16 or h<=dmg*1.27) then
            -- Account for approach already included in ETA. An ally still needs
            -- to be alive when we arrive and there must be time for the next CS.
            local remain=(left-dmg)/max(16,slope,drop/eta)
            local move=extra/ms
            local window=remain+move
            local credit=-max(0,window)-.5*move+.46*risk+(u:GetAttackRange()>320 and .38 or 0)
            if window<(cfg.intercept or 1.22) and credit>interceptValue then
                intercept=u;deadline=window;interceptValue=credit
            end
        end
"""+key)
        key="    local exposed=friend==0 and (front>0 or fd<botRange+145)"
        edit(key,"""    if intercept and hp>(cfg.guardHp or .34) and threatened<2 and not targetMe and
        soon>max(0,deadline)+(cfg.guardGap or 1.04) and (not ranged or fd>range*.64) then
        local q=intercept:GetLocation()
        local r=dist(loc,q)
        if r>range-31 and r<range+425 then
            local target=behind(q,ranged and max(range-153,200) or min(86,range*.50))
            if not unsafe(target) then
                if cfg.collect then print(fmt('V5_PROTECT %d %d %.3f %.3f %.1f',id,step,deadline,soon,r)) end
                return walk(target)
            end
        elseif r<=range-31 and deadline<.33 and deadline>-.05 and cd<.44 then
            return
        end
    end
"""+key)
    (d/(child+'.lua')).write_text(s)
if __name__=='__main__':
    import sys
    generate(*sys.argv[1:])
