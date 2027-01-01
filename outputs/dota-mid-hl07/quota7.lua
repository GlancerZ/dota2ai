-- One purchasing Bot VM per team in this 1v1 lab. Stock is for the team, not a per-hero allowance.
local stock7=(function()
    local stock=__RULES__
    local function get(key,t)
        local s=stock[key]
        if s then
            while s.next and t+.00001>=s.next do
                s.have=math.min(s.cap,s.have+1)
                if s.have==s.cap then s.next=nil else s.next=s.next+s.interval end
            end
        end
        return s
    end
    return function(bot,key,t,player)
        local s=get(key,t)
        if s and s.have<1 then
            print(string.format('V5_LIMIT %d %.4f %s',player,t,key))
            return 82
        end
        local before=bot:GetGold()
        local status=bot:ActionImmediate_PurchaseItem(key)
        if s and (status==-1 or s.price>0 and before-bot:GetGold()==s.price) then
            if s.have==s.cap then s.next=t+s.interval end
            s.have=s.have-1
            print(string.format('V5_STOCK %d %.4f %s %d',player,t,key,s.have))
        end
        return status
    end
end)()

