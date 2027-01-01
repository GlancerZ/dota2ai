-- Optional secondary-rules shop. Never has access to AddItem or external funds.
-- All purchases and courier requests use the hero's bot VM, including DK.
local function delivery()
    local action,nextStep,idx,shipAt=nil,5,1,0
    return function(bot,id,t)
        local cfg=PROFILE[id]
        if not cfg or not cfg.delivery or not bot.GetItemInSlot or t<5 then return end
        if not bot:IsAlive() then action=nil;return end
        if action then
            if t-action.sent<8/30-.00012 then return end
            local a=action;action=nil
            if t-a.sent>.62 then return end
            if a.kind=='buy' then
                local before=bot:GetGold()
                if before>=a.cost and a.cost>0 and GetItemCost(a.name)==a.cost then
                    local status=bot:ActionImmediate_PurchaseItem(a.name)
                    local after=bot:GetGold()
                    local ok=before-after==a.cost
                    if ok then idx=idx+1;nextStep=t+.2 else nextStep=t+6 end
                    print(fmt('A_BUILD %d %.6f %.6f %d %s %d %d %d',id,a.sent,t,bit(ok),a.name,a.cost,before,after))
                    print(fmt('V5_DELIVERY %d %.6f %d %s %d %s',id,t,idx,a.name,bot:GetStashValue(),tostring(status)))
                end
            elseif a.kind=='call' and exists(a.unit) and bot:GetStashValue()>0 and a.unit:IsAlive() then
                local ok=bot:ActionImmediate_Courier(a.unit,a.order)
                shipAt=t+(ok and 13 or 2)
                print(fmt('V5_SHIP %d %.6f %.6f %d %s %d',id,a.sent,t,a.order,tostring(ok),bot:GetStashValue()))
            end
            return
        end
        if t<nextStep or math.floor(t*30+.5)%4~=0 then return end
        nextStep=t+.4
        if not GetNumCouriers or GetNumCouriers()~=1 or not GetCourier or not bot.ActionImmediate_Courier then return end
        local courier=GetCourier(0)
        if not exists(courier) or not courier:IsAlive() then return end
        if t>shipAt and bot:GetStashValue()>0 and COURIER_ACTION_TAKE_AND_TRANSFER_ITEMS then
            action={kind='call',unit=courier,sent=t,order=COURIER_ACTION_TAKE_AND_TRANSFER_ITEMS}
            return
        end
        local name=cfg.delivery[idx]
        if name and GetItemCost and bot:GetStashValue()==0 then
            local cost=GetItemCost(name)
            if cost and cost>0 and bot:GetGold()>=cost then
                action={kind='buy',cost=cost,name=name,sent=t}
            end
        end
    end
end

