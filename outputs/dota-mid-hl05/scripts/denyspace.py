"""When the ordinary approach holds an attack for an imminent last hit,
ask whether an otherwise accepted deny is worth taking first."""
from scripts.race import edit
fields='ranged hit early gone next risk z margin dmg distance f_light slope forecast hp elevation target_cast sources cd force soon soon_z soon_eta soon_gap soon_risk soon_hp soon_level slot period dist_hero friendly threat'.split()
memory="""                hxQuery.near={max(-3,min(4,z)),eta,extra,risk,h/dmg,p.z-loc.z}
"""
prepare="""    local hxQuery={}
    hxQuery.offer=function(u,m,hit0,early,gone,hit1,risk,z,take,wait,dmg,d,air,slope,predicted,p,n,fire)
            local nearContest=hxQuery.near
            local holdCandidate=hxQuery.proposal
            if ENABLED and nearContest and t>=hxNextDeny and not m.checkedDeny and not best and hp>.36 and
                    not targetMe and threatened<2 and d<range+96 and (hit0>.15 or fire) then
                local value=take+.23*risk+.07*bit(u:GetAttackRange()>320)
                if not holdCandidate or value>holdCandidate.value then
                    local q=nearContest
                    hxQuery.proposal={unit=u,stamp=m,value=value,x={bit(ranged),hit0,early,gone,hit1,risk,z,take-wait,
                        dmg,d,air/dmg,slope/dmg,predicted/dmg,hp,p.z-loc.z,bit(u:GetAttackRange()>320),
                        n,cd,bit(fire),max(-3,soon),q[1],q[2],q[3],q[4],q[5],q[6],slotScore,
                        period,min(1600,fd),friend,threatened}}
                end
            end
    end
"""
reserve="""        if k==6 and soon<(cfg.reserve or .93) then
            hxQuery.offer(u,m,hit0,early,gone,hit1,risk,z,take,wait,dmg,d,air,slope,predicted,p,n,fire)
            return
        end"""
turn="""    local holdCandidate=hxQuery.proposal
    if ENABLED and holdCandidate and not best and t>=hold and t>=hxNextDeny and not recover then
        -- The currently selected hero ability and any forced retreat have priority.
        local x=holdCandidate.x
        holdCandidate.stamp.checkedDeny=true
        hxNextDeny=t+3.132
        local issue=false
        -- CHOOSE
        if issue then return hit(holdCandidate.unit,6) end
    end
"""
random="""        hxTurnDeny=hxTurnDeny+1
        local z=string.sub(cfg.tapeDeny,hxTurnDeny,hxTurnDeny)
        if z~='0' and z~='1' then error('missing deny trial') end
        issue=z=='1'
        local data={}
        for j,v in ipairs(x) do data[j]=fmt('%.5f',v) end
        print(fmt('V5_DNLAB %d %d %d %d %d %s',id,step,hxTurnDeny,holdCandidate.stamp.uid,bit(issue),table.concat(data,' ')))"""
static="""        local gain=freeDeny(x)
        issue=gain>(cfg.denyThreshold or .04)
        if cfg.logDenyPick then
            print(fmt('V5_DNPICK %d %d %d %d %.4f',id,step,holdCandidate.stamp.uid,bit(issue),gain))
        end"""
def augment(s,code=None):
    assert 'hxNextDeny' not in s and 'V5_DNLAB' not in s
    header='local hxNextDeny=-999\n'+('local hxTurnDeny=0\n' if code is None else code+'\n')
    on='cfg.tapeDeny' if code is None else 'cfg.freeDeny'
    anchor='    local function consider(u,k)'
    s=edit(s,anchor,prepare.replace('ENABLED',on)+anchor)
    anchor='                soon=untilHit;stand='
    s=edit(s,anchor,memory+anchor)
    s=edit(s,'        if k==6 and soon<(cfg.reserve or .93) then return end',reserve.replace('ENABLED',on))
    k='    if best then\n        if option then '
    return header+edit(s,k,turn.replace('ENABLED',on).replace('        -- CHOOSE',random if code is None else static)+k)
