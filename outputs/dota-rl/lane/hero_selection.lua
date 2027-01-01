-- DRAFT is supplied per game by the Python driver, indexed by team and position.
local attempts, nextTry = 0, -1000
function Think()
    if GetGameState() ~= GAME_STATE_HERO_SELECTION or DotaTime() < nextTry then return end
    nextTry = DotaTime()+0.25
    local team = GetTeam()
    local players = GetTeamPlayers(team)
    attempts = attempts+1
    if attempts==1 then print("LANEDRAFT", team, #players) end
    for i,id in ipairs(players) do
        local pick = DRAFT[team][i]
        if pick and IsPlayerBot(id) and (GetSelectedHeroName(id) or "")=="" then
            SelectHero(id, "npc_dota_hero_"..pick)
        end
    end
end
function UpdateLaneAssignments()
    local safe = GetTeam()==TEAM_RADIANT and LANE_BOT or LANE_TOP
    local off = GetTeam()==TEAM_RADIANT and LANE_TOP or LANE_BOT
    return {safe, LANE_MID, off, off, safe}
end
