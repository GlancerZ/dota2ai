local function stockcheck()
    local nextStamp=0
    return function(bot,id,t)
        if t<nextStamp then return end
        nextStamp=nextStamp+2
        local observed={}
        for i=0,14 do
            local u=bot:GetItemInSlot(i)
            if exists(u) then observed[#observed+1]=i..'='..u:GetName()..'/'..u:GetCurrentCharges() end
        end
        local nc=GetNumCouriers and GetNumCouriers() or -1
        local c=nc>0 and GetCourier(0) or nil
        print(fmt('V5_GOODS %d %.4f %d %d %d %d %d %s',id,t,bot:GetGold(),bot:GetLastHits(),nc,
            exists(c) and GetCourierState(c) or -1,bot:GetStashValue(),table.concat(observed,',')))
        if t>117 and t<128 and GetRuneStatus then
            for _,j in ipairs({RUNE_POWERUP_1,RUNE_POWERUP_2}) do
                print(fmt('V5_RIVER %d %.4f %d %s %s %s',id,t,j,tostring(GetRuneStatus(j)),
                    tostring(RUNE_STATUS_AVAILABLE),tostring(RUNE_STATUS_MISSING)))
            end
        end
    end
end

