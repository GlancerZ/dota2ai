"""One game per CPU cache file. No fitted statistics or selection from held-out games."""
import sys,time,json,torch,hashlib
from pathlib import Path
from dataset import load_single
def prepare(mid):
    Path('cache').mkdir(exist_ok=True)
    file=Path('data/pro-'+mid+'.jsonl.gz');out=Path('cache',mid+'.pt')
    if not file.exists() or not file.with_name('pro-'+mid+'.json').exists():return False
    if Path('tmp',mid+'.error').exists():return False
    if out.exists() and out.stat().st_mtime>file.stat().st_mtime:return True
    x,v,y=load_single(file)
    idx=y[...,0]>0
    if idx.sum()<8000:raise ValueError('Insufficient coverage')
    fingerprint=hashlib.sha256(file.read_bytes()).hexdigest()
    torch.save(dict(x=x,valid=v,y=y,hash=fingerprint),out.with_suffix('.tmp'))
    out.with_suffix('.tmp').replace(out)
    print('cache',mid,int(idx.sum()),int(((y[...,2]==1)&idx).sum()),flush=True)
    return True
def main():
    torch.set_num_threads(1)
    plan=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'splits.json'))
    Path('cache').mkdir(exist_ok=True)
    failures=[]
    pending=set(plan); deadline=time.monotonic()+int(sys.argv[2] if len(sys.argv)>2 else '0')
    while pending:
        for mid in sorted(pending):
            try:
                if prepare(mid):pending.remove(mid)
            except Exception as exc:
                print('failure',mid,repr(exc),flush=True);pending.remove(mid);failures.append(mid)
        if time.monotonic()>=deadline:break
        if pending:time.sleep(.5)
    if pending or failures:raise SystemExit('incomplete '+str(sorted(pending.union(failures))))
if __name__=='__main__':main()
