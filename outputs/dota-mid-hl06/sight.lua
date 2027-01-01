-- Server-only audit. Never send this stream to the policy.
  local function watchLabel(u)
      if not u or u:IsNull() then return end
      local key=u:GetUnitName()
      if key=='npc_dota_observer_wards' then return 'observer' end
      if key=='npc_dota_sentry_wards' then return 'sentry' end
  end
  local function timestamp() return GameRules:GetDOTATime(false,false) end
  ListenToGameEvent('npc_spawned',function(e)
      local unit=e.entindex and EntIndexToHScript(e.entindex)
      local key=watchLabel(unit)
      if key then
          local birth=timestamp()
          GameRules:GetGameModeEntity():SetContextThink("hl6Audit_"..e.entindex,function()
          if unit:IsNull() then return end
          local loc=unit:GetAbsOrigin()
          print(string.format('OB_PLANT %d %.4f %s %d %.1f %.1f',unit:GetTeamNumber()-2,birth,key,e.entindex,loc.x,loc.y))
          end,.06)
      end
  end,nil)
  ListenToGameEvent('entity_killed',function(e)
      local unit=e.entindex_killed and EntIndexToHScript(e.entindex_killed)
      local key=watchLabel(unit)
      if not key then return end
      local by=e.entindex_attacker and EntIndexToHScript(e.entindex_attacker)
      local p=by and not by:IsNull() and by:IsRealHero() and by:GetPlayerOwnerID() or -1
      print(string.format('OB_REMOVE %d %.4f %s %d %d',p,timestamp(),key,e.entindex_killed,unit:GetTeamNumber()-2))
  end,nil)
  ListenToGameEvent('dota_item_purchased',function(e)
       print('OB_BUY '..tostring(e.PlayerID or -1)..' '..timestamp()..' '..tostring(e.itemname))
  end,nil)

  -- Some tutorial starts leave bounty entities exactly under the river runes.
  -- Retire only those present before the first normal cycle, symmetrically.
  local cleared=false
  GameRules:GetGameModeEntity():SetContextThink('riverReset',function()
      if GameRules:State_Get()~=DOTA_GAMERULES_STATE_GAME_IN_PROGRESS or timestamp()<90 then return .4 end
      if cleared or timestamp()>100 then return end
      cleared=true
      for _,v in pairs(Entities:FindAllByClassname("dota_item_rune")) do
          local l=v:GetAbsOrigin()
          if (l.x+1640)^2+(l.y-1112)^2<140^2 or (l.x-1180)^2+(l.y+1216)^2<140^2 then
              print('OB_RESET -1 '..timestamp()..' '..v:entindex())
              UTIL_Remove(v)
          end
      end
  end,.3)
