-- Four visible snapshots. One-query causal self-attention, last-token residual and FFN.
local predict=(function()
    local w=__WEIGHTS__
    local function dense(k,x,y,nonlinear)
        local a,b=w[k..'_weight'],w[k..'_bias']
        local out={}
        for i=1,#a do
            local r=a[i]
            local v=b[i]+(y and y[i] or 0)
            for j=1,#r do v=v+r[j]*x[j] end
            out[i]=nonlinear and (2/(1+math.exp(-2*v))-1) or v
        end
        return out
    end
    return function(h)
        local e={}
        for t=1,4 do e[t]=dense('embed',h[t],w.pos[t],true) end
        local q=dense('query',e[4])
        local z,peak={},-math.huge
        for t=1,4 do
            local k=dense('key',e[t]);local a=0
            for j=1,#k do a=a+q[j]*k[j] end
            z[t]=a/4;peak=math.max(peak,z[t])
        end
        local pool,total={},0
        for t=1,4 do
            local prob=math.exp(z[t]-peak);total=total+prob
            local v=dense('value',e[t])
            for j=1,#v do pool[j]=(pool[j] or 0)+prob*v[j] end
        end
        for j=1,#pool do pool[j]=pool[j]/total end
        local mix=dense('out',pool,e[4])
        local y=dense('head',dense('back',dense('ff',mix,nil,true),mix))
        for j=1,4 do y[j]=1/(1+math.exp(-y[j])) end
        return y
    end
end)()
