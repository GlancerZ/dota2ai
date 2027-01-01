from base7 import *
import torch, numpy as np
from torch import nn
torch.set_num_threads(3)
torch.manual_seed(7111)
class Actor(nn.Module):
    def __init__(self):
        super().__init__()
        self.hidden=nn.Linear(32,24)
        self.out=nn.Linear(24,5)
        nn.init.zeros_(self.out.weight)
        self.out.bias.data.copy_(torch.tensor([-.34,-.18,.35,.06,.87]))
    def forward(self,x):
        return .04+.92*torch.sigmoid(self.out(torch.tanh(self.hidden(x))))
    def export(self,key):
        d={k.replace('.','_'):v.tolist() for k,v in self.state_dict().items()}
        freeze(models/(key+'.json'),dumps(d))
        return d
    def load(self,key):
        d=json.loads((models/(key+'.json')).read_text())
        self.load_state_dict({k:torch.tensor(d[k.replace('.','_')]) for k in self.state_dict()})
        return self
if __name__=='__main__':
    net=Actor()
    print('Actor params',sum(a.numel() for a in net.parameters()))
    net.export('init')
    from run7 import build
    build('init')
