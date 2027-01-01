    if cfg.diagnose and t>4 and step%56==0 then
        local names=cfg.skills or {}
        for _,key in ipairs(names) do
            local a=bot:GetAbilityByName(key)
            if exists(a) and a:GetLevel()>0 and (learned[key] or 0)<a:GetLevel() then
                learned[key]=a:GetLevel()
                local features={a:GetName(),tostring(a:GetLevel())}
                for _,f in ipairs({'damage','radius','arrow_speed','arrow_width','powershot_damage','damage_reduction','arrow_damage','orb_speed','speed','shadowraze_damage','shadowraze_radius','max_distance','start_radius','end_radius','distance','impact_damage','flame_guard_dps','damage_per_second','radius_start','radius_end','creep_damage_penalty_pct','bonus_hero_damage','creep_damage_pct','bonus_damage','hero_damage','damage_reduction_pct'}) do
                    local x
                    if a.GetSpecialValueInt then x=a:GetSpecialValueInt(f)
                    elseif a.GetSpecialValueFor then x=a:GetSpecialValueFor(f) end
                    if x and x~=0 then features[#features+1]=f..'='..x end
                end
                print(fmt('V5_SPELLINFO %d %d %s',id,step,table.concat(features,' ')))
            end
        end
    end

