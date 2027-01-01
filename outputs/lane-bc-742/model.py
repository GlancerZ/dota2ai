"""Tiny mixed-domain behavior cloning. Recurrent Mamba-1 in plain PyTorch, no CUDA extensions."""
import math
import torch
import torch.nn.functional as F
from torch import nn

D=48; MEMORY=8; FEATURES=26; CLASSES=('move','attack','wait','idle')
class Mamba(nn.Module):
    """Mamba-1 block with causal depthwise convolution and input-dependent dt, B and C."""
    def __init__(self,d=D,n=MEMORY):
        super().__init__()
        h=d*2; rank=math.ceil(d/16)
        self.h=h;self.n=n;self.rank=rank
        self.norm=nn.LayerNorm(d)
        self.in_proj=nn.Linear(d,h*2,bias=False)
        self.conv=nn.Conv1d(h,h,4,groups=h,padding=3)
        self.params=nn.Linear(h,rank+2*n,bias=False)
        self.delta=nn.Linear(rank,h)
        dt=torch.empty(h).uniform_(math.log(.002),math.log(.1)).exp()
        with torch.no_grad(): self.delta.bias.copy_(dt.expm1().log())
        self.A_log=nn.Parameter(torch.arange(1,n+1,dtype=torch.float32).log().repeat(h,1))
        self.skip=nn.Parameter(torch.ones(h))
        self.out_proj=nn.Linear(h,d,bias=False)
    def forward(self,x):
        u,z=self.in_proj(self.norm(x)).chunk(2,-1)
        u=F.silu(self.conv(u.transpose(1,2))[:,:,:x.shape[1]].transpose(1,2))
        dt,B,C=self.params(u).split([self.rank,self.n,self.n],-1)
        dt=F.softplus(self.delta(dt))
        decay=torch.exp(-dt.unsqueeze(-1)*self.A_log.exp())
        drive=(dt*u).unsqueeze(-1)*B.unsqueeze(-2)
        state=torch.zeros_like(drive[:,0]);ys=[]
        for a,b,c in zip(decay.unbind(1),drive.unbind(1),C.unbind(1)):
            state=a*state+b
            ys.append((state*c.unsqueeze(-2)).sum(-1))
        return x+self.out_proj((torch.stack(ys,1)+self.skip*u)*F.silu(z))

class Policy(nn.Module):
    def __init__(self):
        super().__init__()
        self.tokens=nn.Sequential(nn.Linear(FEATURES,D),nn.SiLU(),nn.Linear(D,D))
        self.encoder=nn.TransformerEncoder(nn.TransformerEncoderLayer(
            D,4,2*D,dropout=0.,activation='gelu',batch_first=True,norm_first=True),1,enable_nested_tensor=False)
        self.temporal=Mamba()
        self.norm=nn.LayerNorm(D)
        self.act=nn.Linear(D,4)
        self.queries=nn.Linear(D,2*D)
        self.key=nn.Linear(D,D)
        self.motion=nn.Sequential(nn.Linear(D,D),nn.SiLU(),nn.Linear(D,3))
        self.hit=nn.Linear(D,1)
    def forward(self,x,valid):
        b,t,n,_=x.shape
        f=self.encoder(self.tokens(x.flatten(0,1)),src_key_padding_mask=~valid.flatten(0,1)).reshape(b,t,n,D)
        h=self.norm(self.temporal(f[:,:,0]))
        scores=(self.queries(h).view(b,t,2,D)@self.key(f).transpose(-2,-1))/math.sqrt(D)
        scores=scores.masked_fill(~valid.unsqueeze(2),-1e4)
        # index 0 represents the lane front for scripted motion. It cannot be attacked.
        target=scores[:,:,0].clone()
        target[:,:,0]=-1e4
        raw=self.motion(h)
        # Predict residual movement around the most recent click, in the delayed world frame.
        base=x[:,:,0,21:24]
        direction=base[...,:2]+raw[...,:2]
        log_length=raw[...,2:3]+base[...,2:3]
        return self.act(h),target,scores[:,:,1],torch.cat((direction,log_length),-1),self.hit(h).squeeze(-1)
