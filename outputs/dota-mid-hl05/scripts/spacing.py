"""Walk outside a ready ranged opponent's reach between farm windows.
The timer uses only releases seen since the start of continuous vision."""
from scripts.race import edit
def augment(s):
    k='local lastMode=0'
    s=edit(s,k+'\n',k+'\nlocal watched,attached,latest=nil,-1,-1\n')
    k='    local function consider(u,k)'
    s=edit(s,k,"""    local setBack,breath,armed=false,0,false
    if cfg.spacing and visible(foe) and botRange>=345 then
        if watched~=foe or now-latest>.19 then attached=now end
        latest=now;watched=foe
        local fired=foe:GetLastAttackTime()
        if fired>=attached and fired<=now+.05 and fired>0 then
            breath=max(0,fired+foe:GetSecondsPerAttack()-foe:GetAttackPoint()-now)
        end
        armed=foe:GetAttackTarget()==bot
        setBack=breath<(cfg.enemyFree or .48)
    else watched=nil end
"""+k)
    k='    if intercept and hp>(cfg.guardHp or .34)'
    s=edit(s,k,"""    local spacing=watched and cfg.spacing and fd<1180 and not targetMe and not unsafe(loc)
    if spacing and setBack and fd<botRange+(cfg.clearance or 92) and
        (armed or hp<(cfg.caution or .71) or botRange>range+60) then
        local window=soon
        if focus and visible(focus) then
            local edge=dist(loc,focus:GetLocation())-range
            window=min(window,soon-max(0,edge)/ms*.46)
        end
        if window>(cfg.rejoin or 1.10) and not (intercept and deadline<.49 and hp>.55) then
            local away=behind(loc,min(310,max(134,botRange-fd+(cfg.padding or 135))))
            if (not focus or dist(away,focus:GetLocation())<1215) and not unsafe(away) then
                if cfg.collect and t>=walkAt then print(fmt('V5_SPACE %d %d %.2f %.0f %.2f %.2f %d',id,step,breath,fd,window,hp,bit(armed))) end
                return walk(away)
            end
        end
    end
"""+k)
    k='    if unsafe(stand) then return walk(behind(loc,180)) end'
    s=edit(s,k,"""    if spacing and breath>(cfg.strideAt or .53) and hp>.38 and threatened<2 and
        soon<(cfg.closeTime or .88) and focus and visible(focus) and not unsafe(target) then
        local spot=behind(target,ranged and max(205,range-(cfg.pursue or 239)) or min(92,range*.52))
        if not unsafe(spot) then
            if cfg.collect and t>=walkAt then print(fmt('V5_STEP %d %d %.2f %.0f %.2f %.2f',id,step,breath,fd,soon,hp)) end
            stand=spot
        end
    end
"""+k)
    return s
