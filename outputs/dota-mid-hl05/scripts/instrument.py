"""Collect selected swing geometry for empirical calibration, with no choice or clock changes."""
from pathlib import Path
d=Path(__file__).resolve().parent.parent/'policies'
def augment(s):
    if 'V5_SWING' in s:return s
    def edit(a,b):
        nonlocal s
        assert s.count(a)==1,a
        s=s.replace(a,b)
    edit('local memo,serial={},0','local oldPos,oldTime=nil,nil\nlocal memo,serial={},0')
    edit('    local step=math.floor(t*7.5+.5)','''    local step=math.floor(t*7.5+.5)
    local lvx,lvy=0,0
    if oldPos and t-oldTime<.38 and t>oldTime then
        lvx=(loc.x-oldPos.x)/(t-oldTime);lvy=(loc.y-oldPos.y)/(t-oldTime)
    end
    oldPos=Vector(loc.x,loc.y,loc.z);oldTime=t
    local function movement(u,p,d)
        local m=memo[u] or {}
        local dx=(p.x-loc.x)/max(1,d)
        local dy=(p.y-loc.y)/max(1,d)
        local f=bot:GetFacing()*math.pi/180
        local cosine=max(-1,min(1,dx*math.cos(f)+dy*math.sin(f)))
        local forward=dx*lvx+dy*lvy
        local moving=(m.vx or 0)*dx+(m.vy or 0)*dy
        local speed=bot.GetAttackSpeed and bot:GetAttackSpeed() or 1.7/max(.3,period)
        if not speed or speed<.4 or speed>8 then speed=1.7/max(.3,period) end
        return speed,cosine,forward,moving
    end''')
    edit('        m.slope=slope','''        m.slope=slope
        m.vx=0;m.vy=0
        if m.px and t>m.last and t-m.last<.33 then
            m.vx=(p.x-m.px)/(t-m.last)
            m.vy=(p.y-m.py)/(t-m.last)
        end
        m.last=t;m.px=p.x;m.py=p.y''')
    key="        print(fmt('CS_Q"
    edit(key,"""        if kind==5 or kind==6 then
            local speed,cosine,forward,moving=movement(u,p,d)
            print(fmt('V5_SWING %d %d %d %d %.3f %.4f %.4f %.3f %.1f %.1f %.0f %.0f %.0f %.0f %.1f %.3f %.2f %.1f',id,step,kind,stampUnit(u).uid,point,speed,period,cosine,forward,moving,range,proj,ms,d,p.z-loc.z,cd,t-walkAt+.28,hp))
        end
"""+key)
    # Inside consider(), k is the unit type. The outer kind tracks the best
    # candidate so far, which can still be zero. Only the log uses this field.
    return s.replace('id,step,kind,m.uid,hit0,gone','id,step,k,m.uid,hit0,gone')
def generate(src,dst):
    t=(d/(src+'.lua')).read_text()
    (d/(dst+'.lua')).write_text(augment(t))
if __name__=='__main__':
    import sys
    generate(*sys.argv[1:])
