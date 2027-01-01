-- Run by test_lane.py after loading reaction.lua. Simulated unit handles, not a human match.
function Vector(x,y,z) return {x=x,y=y,z=z} end
local b={x=0,stunned=false,hex=false,silenced=false,muted=false,sent={}}
local u={x=500,visible=true}
function GetUnitToUnitDistance(a,c) return math.abs(a.x-c.x) end
function GetUnitToLocationDistance(a,c) return math.abs(a.x-c.x) end
function b:IsAlive() return true end
function b:IsStunned() return self.stunned end
function b:IsHexed() return self.hex end
function b:IsMuted() return self.muted end
function b:IsSilenced() return self.silenced end
function b:IsChanneling() return false end
function b:Action_UseAbilityOnLocation(a,p)
    self.x=p.x
    table.insert(self.sent,a:GetName())
end
function b:Action_UseAbilityOnEntity(a,target)
    assert(target==u)
    table.insert(self.sent,a:GetName())
end
function u:IsAlive() return true end
function u:CanBeSeen() return self.visible end
function u:GetLocation() return Vector(self.x,0,0) end
function u:GetCurrentMovementSpeed() return 300 end
function u:IsInvulnerable() return false end
local function ability(name,range)
    return {GetName=function() return name end,GetCastRange=function() return range end,
            IsFullyCastable=function() return true end}
end
local spell,blink,hex=ability('silence',600),ability('item_blink',1200),ability('item_sheepstick',800)
local gate=newReaction(250,0,42)
-- An enemy has just appeared. No counter can be issued on this or the next seven 30 Hz ticks.
u.visible=false
assert(not gate:plan(0,'control',u,nil,spell))
u.visible=true
assert(gate:plan(0,'control',u,nil,spell))
for i=0,7 do assert(not gate:poll(i/30,b) and #b.sent==0) end
assert(gate:poll(8/30,b).ok and #b.sent==1)
-- Already visible enemy blinks while the previous aim is pending. Restart the entire delay.
u.x=1100
assert(gate:plan(1,'control',u,nil,spell))
for i=0,6 do assert(not gate:poll(1+i/30,b)) end
u.x=100
assert(not gate:poll(1.233,b).ok and #b.sent==1)
assert(gate:plan(1.233,'control',u,nil,spell))
for i=0,7 do assert(not gate:poll(1.233+i/30,b)) end
b.hex=true
assert(not gate:poll(1.5,b).ok and #b.sent==1)
b.hex=false
-- Hidden for just one tick. An old command must not survive reacquisition.
assert(gate:plan(2,'control',u,nil,spell))
u.visible=false
assert(not gate:poll(2.03,b).ok)
u.visible=true
assert(not gate:poll(2.5,b) and #b.sent==1)
-- A precommitted blink + hex cannot change targets or skip the initial latency.
u.x=1250
assert(gate:plan(3,'blink_control',u,Vector(1100,0,0),blink,hex))
assert(not gate:plan(3.05,'control',u,nil,spell))
for i=0,7 do assert(not gate:poll(3+i/30,b)) end
assert(gate:poll(3.27,b).ok and b.sent[2]=='item_blink')
assert(not gate:poll(3.35,b))
assert(gate:poll(3.38,b).ok and b.sent[3]=='item_sheepstick')
-- A changed target position invalidates even the precommitted follow-up.
assert(gate:plan(4,'blink_control',u,Vector(500,0,0),blink,hex))
for i=0,7 do assert(not gate:poll(4+i/30,b)) end
assert(gate:poll(4.27,b).ok and b.sent[4]=='item_blink')
u.x=600
assert(not gate:poll(4.31,b).ok and #b.sent==4)
-- A new decision must always wait, including immediate retries.
assert(not gate:plan(5,'follow',u,nil,hex))
assert(gate:plan(5,'control',u,nil,spell))
assert(not gate:poll(5.1,b))
assert(not gate:poll(5.2,b))
b.silenced=true
assert(not gate:poll(5.26,b).ok and #b.sent==4)
print('Reaction checks passed')
