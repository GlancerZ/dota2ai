-- Per-player streaming implementation of the 49,976-parameter policy.
local function policyNew(w)
    local exp,sqrt,log,abs,max,min=math.exp,math.sqrt,math.log,math.abs,math.max,math.min
    local function sigmoid(x) return 1/(1+exp(-x)) end
    local function erf(x)
        local t=1/(1+0.3275911*abs(x))
        local p=(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-0.284496736)*t+0.254829592)*t
        return (x>=0 and 1 or -1)*(1-p*exp(-x*x))
    end
    local function linear(name,x,kind,res)
        local a,b=w[name..'.weight'],w[name..'.bias']
        local y={}
        for i=1,#a do
            local row,s=a[i],b and b[i] or 0
            for j=1,#x do s=s+x[j]*row[j] end
            if kind==1 then s=s*sigmoid(s)
            elseif kind==2 then s=s*0.5*(1+erf(s*0.7071067811865475)) end
            y[i]=res and s+res[i] or s
        end
        return y
    end
    local function norm(name,x)
        local a,b=w[name..'.weight'],w[name..'.bias']
        local mu,s=0,0
        for i=1,48 do mu=mu+x[i] end
        mu=mu/48
        for i=1,48 do s=s+(x[i]-mu)^2 end
        s=1/sqrt(s/48+0.00001)
        local y={}
        for i=1,48 do y[i]=(x[i]-mu)*s*a[i]+b[i] end
        return y
    end
    local prefix='encoder.layers.0.'
    local function spatial(X)
        local y,qkv,F={},{},{}
        for i=1,#X do
            y[i]=linear('tokens.2',linear('tokens.0',X[i],1))
            qkv[i]=linear(prefix..'self_attn.in_proj',norm(prefix..'norm1',y[i]))
        end
        for i=1,#X do
            local a={}
            for first=1,48,12 do
                local sc,hi,Z={},-1e30,0
                for j=1,#X do
                    local q,k,d=qkv[i],qkv[j],0
                    for f=first,first+11 do d=d+q[f]*k[48+f] end
                    sc[j]=d*0.2886751345948129
                    hi=max(hi,sc[j])
                end
                for j=1,#X do sc[j]=exp(sc[j]-hi);Z=Z+sc[j] end
                for f=first,first+11 do
                    local v=0
                    for j=1,#X do v=v+sc[j]*qkv[j][96+f] end
                    a[f]=v/Z
                end
            end
            local x=linear(prefix..'self_attn.out_proj',a,0,y[i])
            F[i]=linear(prefix..'linear2',linear(prefix..'linear1',norm(prefix..'norm2',x),2),0,x)
        end
        return F
    end
    local history,S,step={},{},0
    local function temporal(h)
        if step%16==0 then history={};S={} end
        step=step+1
        local raw=linear('temporal.in_proj',norm('temporal.norm',h))
        local conv,bias=w['temporal.conv.weight'],w['temporal.conv.bias']
        local u={}
        for i=1,96 do
            local k,v=conv[i][1],bias[i]
            for j=1,3 do if history[j] then v=v+history[j][i]*k[4-j] end end
            v=v+raw[i]*k[4]
            u[i]=v*sigmoid(v)
        end
        history={raw,history[1],history[2]}
        local p=linear('temporal.params',u)
        local dt=linear('temporal.delta',{p[1],p[2],p[3]})
        local out={}
        for i=1,96 do
            local d=dt[i]>20 and dt[i] or log(1+exp(dt[i]))
            local s=S[i] or {}
            local A=w['temporal.A_log'][i]
            local y=w['temporal.skip'][i]*u[i]
            for j=1,8 do
                s[j]=exp(-d*exp(A[j]))*(s[j] or 0)+d*u[i]*p[3+j]
                y=y+s[j]*p[11+j]
            end
            S[i]=s
            out[i]=y*raw[96+i]*sigmoid(raw[96+i])
        end
        return norm('norm',linear('temporal.out_proj',out,0,h))
    end
    return function(X)
        local F=spatial(X)
        local h=temporal(F[1])
        local logits=linear('act',h)
        local query=linear('queries',h)
        local best,high,scores=0,-1e30,{}
        for i=2,#F do
            local key=linear('key',F[i])
            local v=0
            for j=1,48 do v=v+query[j]*key[j] end
            scores[i-1]=v/sqrt(48)
            if v>high then best=i-1; high=v end
        end
        local m=linear('motion.2',linear('motion.0',h,1))
        for i=1,3 do m[i]=m[i]+X[1][21+i] end
        local a=1
        for i=1,4 do
            logits[i]=logits[i]+w.offset[i]
            if i==2 and best==0 then logits[i]=-1e4 end
            if logits[i]>logits[a] then a=i end
        end
        return a,best,m,logits,scores
    end
end
