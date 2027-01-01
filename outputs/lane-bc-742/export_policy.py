from pathlib import Path
import json,sys,hashlib,torch
def literal(v):
    if isinstance(v,list):return '{'+','.join(literal(x) for x in v)+'}'
    return format(float(v),'.9g')
def emit(src,out):
    src=Path(src)
    x=torch.load(src/'lane-mamba.pt',map_location='cpu',weights_only=True)
    s=x['state']
    assert x['parameters']==sum(a.numel() for a in s.values())==49976
    lines=['local function policyWeights()','return {']
    for k,v in s.items():
        k=k.replace('in_proj_weight','in_proj.weight').replace('in_proj_bias','in_proj.bias')
        lines.append('["'+k+'"]='+literal(v.tolist())+',')
    lines.append('offset='+literal(json.load(open(src/'calibration.json'))['logit_offsets']))
    lines+=['}','end','']
    out=Path(out)
    out.write_text('\n'.join(lines))
    print(src,hashlib.sha256(out.read_bytes()).hexdigest(),out.stat().st_size)
if __name__=='__main__':emit(sys.argv[1],sys.argv[2])
