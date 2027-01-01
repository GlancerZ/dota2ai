-- Each head compares an action to continuing lane play until the next opportunity.
-- All inputs are available at decision time, including the previous forecaster's outputs.
local agent=(function()
    local weights=__ACTOR__
    local rng={}
    local function draw(h,cfg,id)
        local x=rng[h] or ((CONFIG.seed*65537+cfg.heroIndex*51239+h*919393+id*111271)%2147483646+1)
        x=x*48271%2147483647
        rng[h]=x
        return x/2147483647
    end
    local function infer(x,h)
        local y=weights.out_bias[h]
        for i,b in ipairs(weights.hidden_bias) do
            local v=b
            local row=weights.hidden_weight[i]
            for j=1,#x do v=v+row[j]*x[j] end
            y=y+weights.out_weight[h][i]*(2/(1+math.exp(-2*v))-1)
        end
        return .04+.92/(1+math.exp(-y))
    end
    local function lowest(group)
        local hp=420
        for _,u in ipairs(group) do if visible(u) then hp=min(hp,u:GetHealth()) end end
        return hp/420
    end
    local function act(i,bot,id,step,cfg,foe,fd,hp,soon,best,range,cd,enemy,own,threat,loc,distTo,phase,extra)
        local seen=fd<1400 and visible(foe)
        local b=nil
        for j=0,5 do
            local a=bot:GetItemInSlot(j)
            if exists(a) and a:GetName()=='item_bottle' then b=a end
        end
        local x={plan.p[1],plan.p[2],plan.p[3],plan.p[4],
            hp,bot:GetMana()/max(1,bot:GetMaxMana()),seen and foe:GetHealth()/max(1,foe:GetMaxHealth()) or .5,
            min(1,fd/1300),min(1,range/650),min(6,#enemy)/6,min(6,#own)/6,lowest(enemy),lowest(own),
            min(3,threat)/3,max(0,min(1,soon/3)),bit(best),max(0,min(1,cd/1.5)),step/2250,
            max(-1,min(1,(loc.x+loc.y)*(1-2*id)/2100)),min(1,abs(loc.x-loc.y)/1150),
            bit(b),b and min(1,b:GetCurrentCharges()/3) or 0,bit(seen),
            min(1,distTo),phase,max(-1,min(1,extra))}
        for j=1,6 do x[26+j]=bit(j==cfg.heroIndex) end
        local p=infer(x,i)
        local r=draw(i,cfg,id)
        local take=r<p
        for j=1,#x do x[j]=fmt('%.6f',x[j]) end
        print(fmt('V5_CHOICE %d %d %d %d %.8f %.8f %s',id,step,i,bit(take),p,r,table.concat(x,' ')))
        return take
    end
    return act
end)()

