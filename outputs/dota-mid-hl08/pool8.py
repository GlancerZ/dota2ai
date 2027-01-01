"""Frozen-opponent matches layered on top of the locked HL08 schedule from round 3."""
import json,random,collections,math,copy
import numpy as np
import journal8 as j
import plan8 as base
from field8 import BOTS,ROOT,SEVEN,sha,score
FIRST=3
DIR=ROOT/'pool'
LEGACY=('a01','a02')
def fingerprint(weights):
    # Same tensor values can have different JSON whitespace.
    return sha(j.encode(weights))
def setup():
    DIR.mkdir(exist_ok=True)
    for key in LEGACY:
        j.once(DIR/(key+'.json'),(SEVEN/'models'/(key+'.json')).read_bytes())
    meta=dict(start=FIRST,base_run=sha((ROOT/'run.json').read_bytes()),latest=60,history=20,
        reserve_evaluation='ck0000',groups={'recent':8,'older':8,'legacy':4},
        code=sha((ROOT/'pool8.py').read_bytes()),legacy={key:sha((DIR/(key+'.json')).read_bytes()) for key in LEGACY})
    j.once(DIR/'config.json',j.encode(meta))
def path(key):
    if key in LEGACY:return DIR/(key+'.json')
    assert len(key)==6 and key.startswith('ck') and key[2:].isdigit()
    return j.model(int(key[2:]))
def source(key):
    blob=path(key).read_bytes()
    if key in LEGACY:
        expected=json.loads((DIR/'config.json').read_bytes())['legacy'][key]
    else:
        n=int(key[2:])
        expected=json.loads(j.report(n,False).read_bytes())['checkpoint_sha'] if n else sha(j.START.read_bytes())
    assert sha(blob)==expected,('opponent digest',key)
    return json.loads(blob)
def roster(k):
    assert k>=FIRST
    seen={fingerprint(source(f'ck{k-1:04}')),fingerprint(source('ck0000'))}
    recent=[];legacy=[]
    for name in [*LEGACY]+[f'ck{i:04}' for i in range(k-2,0,-1)]:
        h=fingerprint(source(name))
        if h in seen:continue
        seen.add(h)
        (legacy if name in LEGACY else recent).append(name)
    return recent,legacy
def choose(k,recent,legacy):
    # Balance the early small pool, then rotate across the entire archive.
    rng=random.Random(8151000+k)
    assert recent or legacy
    def draw(bank,n):
        out=[]
        while len(out)<n:
            x=list(bank);rng.shuffle(x);out.extend(x)
        return out[:n]
    groups=draw(recent[:4] or legacy,4)+draw(recent[4:] or recent[1:] or legacy or recent,4)+draw(legacy or recent,2)
    rng.shuffle(groups)
    return groups
def assign(chunk,k,names,digests):
    # Maintain the original ordered hero counts, mirror quota, seeds and PPO fold IDs.
    # 10 pairs. Each learner hero participates in 1-2 pairs and changes faction.
    rng=random.Random(370001+k)
    order=list(BOTS);rng.shuffle(order)
    a,b,c,d,e,f=order
    pairs=[(order[i],order[(i+1)%6]) for i in range(6)]+[(c,e),(f,d),(a,a),(b,b)]
    rng.shuffle(pairs)
    for key,(learner,opponent) in zip(names,pairs,strict=True):
        indices=[q for q in range(40) if sorted(s['hero'] for s in chunk[2*q]['sides'])==sorted((learner,opponent))]
        block=rng.choice(indices)
        first=rng.randrange(2)
        for flip in (0,1):
            g=chunk[2*block+flip]
            side=(first^flip if learner==opponent else next(i for i,s in enumerate(g['sides']) if s['hero']==learner))
            assert 'opponent' not in g
            g.update(opponent=key,opponent_sha=digests[key],learner=side)
            g['sides'][1-side]['policy']='old'+str(1-side)
    return chunk
def cases(k,test=False):
    chunk=base.cases(k,test)
    if test or k<FIRST:return chunk
    recent,legacy=roster(k)
    names=choose(k,recent,legacy)
    digests={key:sha(path(key).read_bytes()) for key in set(names)}
    assign(chunk,k,names,digests)
    manifest=dict(round=k,learner=j.model(k-1).stem,parent=sha(j.model(k-1).read_bytes()),eligible=recent+legacy,
        schedule_sha=sha(j.encode(chunk)),counts=dict(collections.Counter(g.get('opponent','self') for g in chunk)),
        matches=[dict(match=g['match'],opponent=g['opponent'],sha=g['opponent_sha'],learner=g['learner'],
            heroes=[s['hero'] for s in g['sides']]) for g in chunk if 'opponent' in g])
    j.once(DIR/f'round{k:04}.json',j.encode(manifest))
    return chunk
def presentation(k,test,chunk,actors):
    w=json.loads(j.model(k if test else k-1).read_bytes())
    control=source('ck0000') if test else None
    versions={None:base.version(w,actors,control)}
    for key in sorted(set(g['opponent'] for g in chunk if 'opponent' in g)):
        old=source(key)
        assert fingerprint(w)!=fingerprint(old)
        versions[key]=base.version(w,actors,old)
    return versions
def order(chunk):
    # Dispatch two historical pairs early for runtime checks, keeping original match IDs.
    history=[g for g in chunk if 'opponent' in g]
    first=history[:4]
    return first+[g for g in chunk if g not in first]
def eligible(case,seat):
    return case['match'].startswith('tr') and case['sides'][seat]['policy']=='new'+str(seat)
def check_actor(observations,w):
    a=np.asarray(observations,dtype=float)
    assert len(a)>0 and a.shape[1]==37
    h=np.tanh(a[:,5:]@np.asarray(w['hidden_weight']).T+w['hidden_bias'])
    logits=h@np.asarray(w['out_weight']).T+w['out_bias']
    expected=.04+.92/(1+np.exp(-np.clip(logits[np.arange(len(a)),a[:,1].astype(int)-1],-100,100)))
    err=float(np.max(np.abs(expected-a[:,3])))
    assert err<1e-5,('wrong action probabilities',err)
    return err
def filter_training(record):
    g=record['case']
    kept=[s for s in record['samples'] if eligible(g,s['seat'])]
    record.update(excluded=record['count']-len(kept),samples=kept,count=len(kept),late=sum(s['time']>=300 for s in kept))
    return record
def validate_data(g,raw,wall,identity):
    rec=j.validate_data(g,raw,wall,identity)
    if 'opponent' in g:
        p=g['learner'];key=g['opponent']
        assert eligible(g,p) and not eligible(g,1-p)
        assert sha(path(key).read_bytes())==g['opponent_sha']
        w=j.model(int(g['match'][2:6])-1).read_bytes()
        assert sha(w)==identity
        events=score.events(raw)
        rec['actor_error']=[check_actor(events[p,'V5_CHOICE'],json.loads(w)),check_actor(events[1-p,'V5_CHOICE'],source(key))]
        filter_training(rec)
        assert rec['count']>0
    return rec
def check_record(g,identity):
    rec=j.check_record(g,identity)
    assert all(s['seat'] in (0,1) and eligible(g,s['seat']) and s['hero']==g['sides'][s['seat']]['hero'] for s in rec['samples'])
    if 'opponent' in g:
        assert sha(path(g['opponent']).read_bytes())==g['opponent_sha'] and max(rec['actor_error'])<1e-5
        assert rec['excluded']>=0 and all(s['seat']==g['learner'] for s in rec['samples'])
    return rec

def describe(records):
    learners=[];self_rows=[];versus=collections.defaultdict(list);frozen=[]
    for rec in records:
        g=rec['case']
        if 'opponent' in g:
            p=g['learner']
            a,b=rec['rows'][p],rec['rows'][1-p]
            assert a['policy']=='new'+str(p) and b['policy']=='old'+str(1-p)
            learners.append(a);versus[g['opponent']].append(a);frozen.append(b)
        else:
            learners.extend(rec['rows']);self_rows.extend(rec['rows'])
    assert len(learners)==140 and len(self_rows)==120 and len(frozen)==20
    return dict(train=j.summary(learners),self_only=j.summary(self_rows),history_only=j.summary([r for v in versus.values() for r in v]),
        opponents={key:j.summary(rows)['overall'] for key,rows in sorted(versus.items())},
        frozen=j.summary(frozen),excluded=sum(r.get('excluded',0) for r in records),
        pool_schedule=sha(j.encode([r['case'] for r in records])),
        max_actor_error=max(max(r.get('actor_error',[0])) for r in records))
def commit(k,test,chunk,actors):
    if test or k<FIRST:return j.commit(k,test,chunk,actors)
    import network,optim8
    assert cases(k,False)==chunk
    parent=j.model(k-1);identity=sha(parent.read_bytes())
    records=[check_record(g,identity) for g in chunk]
    data=[s for r in records for s in r.pop('samples')]
    info=dict(round=k,eval=False,finished=j.stamp(),games=len(chunk),input_sha=identity,
        seconds=round(sum(i['wall'] for i in records),2),late=sum(i['late'] for i in records),
        decisions=len(data),mirrors=sum(g['sides'][0]['hero']==g['sides'][1]['hero'] for g in chunk),**describe(records))
    assert len(chunk)==80 and len({s['game'] for s in data})==80
    network.models=j.MODELS
    policy,info['ppo']=optim8.optimize(data,parent.stem)
    w={name.replace('.','_'):v.tolist() for name,v in policy.state_dict().items()}
    base.version(w,actors)
    j.atomic(j.model(k),j.encode(w))
    loaded=network.Actor().load(j.model(k).stem)
    assert all(network.torch.equal(v,loaded.state_dict()[key]) for key,v in policy.state_dict().items())
    blob=j.pack(records)
    j.atomic(j.archive(k,False),blob)
    info.update(checkpoint_sha=sha(j.model(k).read_bytes()),score_sha=sha(blob))
    assert sha(j.archive(k,False).read_bytes())==info['score_sha']
    j.atomic(j.report(k,False),j.encode(info))
    j.drop(k,False)
    return info
