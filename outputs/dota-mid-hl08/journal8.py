"""A single compressed record per uncommitted game. Reports never contain action samples."""
from field8 import ROOT,TMP,SEVEN,sha,b,score,lib,hl,free
from plan8 import cases,ROUNDS,EVAL,N,check
from reward8 import samples,power
import os,time,json,gzip,datetime,statistics as stats,math,collections,sys
MODELS=ROOT/'checkpoints'
HIST=ROOT/'history'
CACHE=TMP/'pending'
START=SEVEN/'models/a03.json'
def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def encode(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'),default=lambda n:n.item())+'\n').encode()
def pack(data):
    return gzip.compress(encode(data),compresslevel=2,mtime=0)
def unpack(path):
    return json.loads(gzip.decompress(path.read_bytes()))
def sync(folder):
    fd=os.open(folder,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def atomic(path,data,durable=True):
    if not isinstance(data,bytes):data=data.encode()
    tmp=path.with_name(path.name+'.part')
    assert not path.is_symlink() and not tmp.is_symlink()
    with tmp.open('wb') as f:
        f.write(data);f.flush()
        if durable:os.fsync(f.fileno())
    os.replace(tmp,path)
    if durable:sync(path.parent)
def once(path,data):
    if path.exists():
        assert path.read_bytes()==data,('changed input',path)
    else:atomic(path,data)
def model(k):
    return MODELS/f'ck{k:04}.json'
def report(k,test):
    return HIST/(('eval' if test else 'round')+f'{k:04}.json')
def pending(case):
    return CACHE/(case['match']+'.json.gz')
def archive(k,test):
    return report(k,test).with_suffix('.scores.gz')
def init_dirs():
    for p in (TMP,CACHE,HIST,MODELS):
        assert not p.is_symlink()
        p.mkdir(parents=True,exist_ok=True)
    once(model(0),START.read_bytes())
def validate_data(case,raw,wall,parent):
    rows,flags=lib.lanescore(raw,case)
    if flags:raise ValueError(flags)
    e=score.events(raw)
    meta=[]
    for p,r in enumerate(rows):
        assert len(e[p,'V5_CHOICE'])>0 and r['min_delay']<999999
        assert r['initial_gold']==600 and r['first_order_gold']==600 and r['steps']>=4497
        item={n:r[n] for n in ('hero','policy','lh5','dn5','verified_lh','deny','gold','xp','netgold','netxp','kills','deaths','ward_lh','steps','min_delay','hurt1','trades','spells','build')}
        item.update(water=sum(x[1]=='7' for x in e[p,'OB_GRAB']),power=sum(power(x) for x in e[p,'OB_GRAB']),
            observer=sum(x[1]=='observer' for x in e[p,'OB_PLANT']),sentry=sum(x[1]=='sentry' for x in e[p,'OB_PLANT']),
            removed=sum(int(x[3])==1-p for x in e[p,'OB_REMOVE']),choices=len(e[p,'V5_CHOICE']))
        meta.append(item)
    if meta[0]['hero']==meta[1]['hero']:
        # Verify symmetry before any move or purchase.
        assert e[0,'A_STATUS'][0][2:10]==e[1,'A_STATUS'][0][2:10]
    data=samples(case,e,rows) if case['match'].startswith('tr') else []
    return dict(case=case,model=parent,raw_sha=sha(raw),rows=meta,wall=wall,finished=stamp(),
        count=len(data),late=sum(x['time']>=300 for x in data),samples=data)
def save_record(record):
    path=pending(record['case'])
    payload=pack(record)
    if len(payload)>1024**2:raise ValueError('compressed game exceeds 1 MiB')
    atomic(path,payload)
    assert sha(path.read_bytes())==sha(payload)
def check_record(case,parent):
    item=unpack(pending(case))
    assert item['case']==case and item['model']==parent and item['count']==len(item['samples'])
    assert case['match'].startswith('ev') or (item['count'] and all(s['game']==case['match'] for s in item['samples']))
    return item
def drop(k,test):
    record=json.loads(report(k,test).read_bytes())
    assert sha(model(k).read_bytes())==record['checkpoint_sha'] and sha(archive(k,test).read_bytes())==record['score_sha']
    # Delete only our own names for this committed batch.
    for case in cases(k,test):
        path=pending(case)
        path.unlink(missing_ok=True)
        path.with_name(path.name+'.part').unlink(missing_ok=True)
    sync(CACHE)
def summary(rows):
    names=['lh5','dn5','verified_lh','deny','gold','xp','netgold','netxp','kills','deaths','water','power','observer','sentry','removed','hurt1']
    def means(v):
        return dict(n=len(v),**{key:round(stats.mean(a[key] for a in v),5) for key in names})
    return dict(overall=means(rows),heroes={hero:means([q for q in rows if q['hero']==hero]) for hero in sorted({q['hero'] for q in rows})})

def commit(k,test,chunk,actors):
    from plan8 import version
    parent=model(k if test else k-1)
    identity=sha(parent.read_bytes())
    assert chunk==cases(k,test)
    data=[];records=[]
    for g in chunk:
        r=check_record(g,identity)
        data.extend(r.pop('samples'));records.append(r)
    rows=[row for r in records for row in r['rows']]
    info=dict(round=k,eval=test,finished=stamp(),games=len(chunk),input_sha=identity,
            seconds=round(sum(i['wall'] for i in records),2),late=sum(i['late'] for i in records),
            decisions=len(data),mirrors=sum(a['sides'][0]['hero']==a['sides'][1]['hero'] for a in chunk))
    if test:
        assert not data and k in EVAL
        for target in ['new','old']:
            arm=[a for a in rows if a['policy'].startswith(target)]
            assert len(arm)==60
            info[target]=summary(arm)
        # Independent fixed reference. Keep raw monetary and XP differences separate.
        diff=info['new']['overall']
        info['control']=sha(model(0).read_bytes())
        info['gold_xp_score']=round(diff['netgold']+.375*diff['netxp'],3)
    else:
        import network,optim8
        network.models=MODELS
        assert all(i['count'] for i in records)
        policy,detail=optim8.optimize(data,parent.stem)
        w={name.replace('.','_'):v.tolist() for name,v in policy.state_dict().items()}
        version(w,actors)
        # An orphan checkpoint without a report is safe to recompute from the saved games.
        atomic(model(k),encode(w))
        check_policy=network.Actor().load(model(k).stem)
        assert all(network.torch.equal(v,check_policy.state_dict()[key]) for key,v in policy.state_dict().items())
        info.update(ppo=detail,train=summary(rows))
    blob=pack(records)
    atomic(archive(k,test),blob)
    info.update(checkpoint_sha=sha(model(k).read_bytes()),score_sha=sha(blob))
    assert sha(archive(k,test).read_bytes())==info['score_sha']
    atomic(report(k,test),encode(info))
    drop(k,test)
    return info
def link_scores():
    items=[json.loads(report(k,True).read_bytes()) for k in sorted(EVAL) if report(k,True).exists()]
    if items:
        item=max(items,key=lambda i:i['gold_xp_score'])
        best=item['round']
        atomic(ROOT/'best.json',encode(dict(round=best,model=str(model(best).relative_to(ROOT)),
            checkpoint_sha=item['checkpoint_sha'],score=item['gold_xp_score'],metric='mean gold lead + 0.375 * mean XP lead vs ck0000',n=item['games'])))
        lines=['round,train_games,eval_games,gold_lead,xp_lead,lh5,dn5,lh10,dn10,water,power,observer,sentry,deward,score']
        for i in items:
            v=i['new']['overall']
            lines.append(','.join(map(str,[i['round'],i['round']*80,i['games']]+[v[u] for u in ('netgold','netxp','lh5','dn5','verified_lh','deny','water','power','observer','sentry','removed')]+[i['gold_xp_score']])))
        atomic(ROOT/'evaluation.csv','\n'.join(lines)+'\n')
def recover():
    """The checkpoint + score hash + report constitute a commit, not just a file name."""
    last=tests=0
    for k in range(1,ROUNDS+1):
        if not report(k,False).exists():break
        info=json.loads(report(k,False).read_bytes())
        assert info['input_sha']==sha(model(k-1).read_bytes()) and info['round']==k and info['games']==80
        drop(k,False)
        last=k
        if k in EVAL:
            if not report(k,True).exists():break
            drop(k,True);tests+=1
    link_scores()
    return last,tests
