-- Local benchmark. Emit one sample per hero per game second, with no commands to heroes.
local previous = -10000
local phase = -1
function CourierUsageThink()
    local now, state = DotaTime(), GetGameState()
    if state ~= phase or now >= previous + 1 then
        previous, phase = now, state
        print(string.format("BOTCLOCK %d %d %.3f %d", GetTeam(), state, now, GetBot():GetPlayerID()))
    end
end
