"""Recompute policies and score only the held-out matches from a finished lane job."""
from pathlib import Path
import json
import sys
import numpy as np
from learn import evaluate
from ppo import check, update, sigmoid, check_batch


def verify(folder):
    def load(name):
        return json.loads((folder/name).read_text())
    summary=load('summary.json')
    if not summary['complete']: raise ValueError('No finished evaluation')
    delays=[]
    def validate_games(label, rows):
        games=load(label+'-games.json')
        if len(games)!=summary['games_per_group']:
            raise ValueError('Missing games')
        for idx,g in enumerate(games):
            w=g['runtime']
            starts=list(g['start_times'].values())
            if (not w['ok'] or w['interfaces']!=['lo'] or w['end']!='lane horizon' or
                    len(starts)!=10 or max(starts)-min(starts)>2 or len(g['heroes'])!=10):
                raise ValueError('Incomplete game')
            group=rows[(rows[:,0]//10)==idx]
            if len(group)!=g['decisions'] or int(group[:,3].sum())!=g['total_hits']:
                raise ValueError('Reward or trace count mismatch')
            if 'reaction_ms' in summary:
                timing=g['reaction']
                if (timing['sent']!=sum(timing['counts'].values()) or
                    timing['min_ms']+.0001<summary['reaction_ms'] or
                    timing['sent']<=0):
                    raise ValueError('Invalid reaction data')
                delays.append(timing)
        return games
    model=check(load('start.json'))
    for i,entry in enumerate(summary['history']):
        seed=summary['seed']+model['updates']*1009
        with np.load(folder/('train-%02d.npz'%i),allow_pickle=False) as archive:
            batch=archive['data']
        validate_games('train-%02d'%i,batch)
        base,stats=update(model,batch,False,seed)
        if summary.get('train_only'):
            model=base
            continue
        model,stats=update(model,batch,True,seed,summary.get('balance',False))
        saved=load('policy-%02d.json'%i)
        for key in ('actor','critic'):
            np.testing.assert_allclose(model[key],saved[key],atol=1e-8)
        model=base if summary.get('selected')=='reference' and i+1<len(summary['history']) else saved
    if summary.get('selected')=='reference':
        for key in ('actor','critic'):
            np.testing.assert_allclose(load('selected.json')[key],base[key],atol=1e-8)
    if summary.get('train_only'):
        return dict(job=summary['job'],reproduced=True,updates=len(summary['history']),
                    training_only=True,selected='reference',eval=None)
    for file,expected in [('policy.json',model),('reference.json',base)]:
        for key in ('actor','critic'):
            np.testing.assert_allclose(load(file)[key],expected[key],atol=1e-8)
    games=[]
    for i in range(2):
        plans=load('eval-%02d-plans.json'%i)
        records=load('eval-%02d-games.json'%i)
        if len(plans)!=len(records) or len(plans)!=summary['games_per_group']:
            raise ValueError('Missing games')
        for j,(p,g) in enumerate(zip(plans,records)):
            mate=plans[j^1]
            if (mate['seed']!=p['seed'] or mate['rosters']!=p['rosters'] or
                    mate['candidate']==p['candidate'] or p['candidate']!=g['candidate_team']):
                raise ValueError('Unpaired games')
            for t in (2,3):
                expected=model if t==p['candidate'] else base
                np.testing.assert_allclose(p['weights'][str(t)],expected['actor'],atol=1e-8)
                hits=sum(g['heroes'][hero]['hits'] for hero in p['rosters'][str(t)])
                if g['team_hits'][str(t)]!=hits: raise ValueError('Incorrect score')
            g['team_hits']={int(k):v for k,v in g['team_hits'].items()}
            games.append(g)
        with np.load(folder/('eval-%02d.npz'%i),allow_pickle=False) as archive:
            traces=archive['data']
        check_batch(traces)
        validate_games('eval-%02d'%i,traces)
        # All-bot mode uses player IDs 0..4 (Radiant) and 5..9 (Dire).
        # Check the actions against the assigned policy, not just the plan file.
        for j,p in enumerate(plans):
            for t in (2,3):
                subset=traces[(traces[:,0]//10==j) & (traces[:,0]%10//5==t-2)]
                if not len(subset): raise ValueError('Missing policy trace')
                expected=sigmoid(subset[:,6:]@p['weights'][str(t)])
                np.testing.assert_allclose(subset[:,5],expected,atol=3e-4)
        if len(traces)!=sum(g['decisions'] for g in records): raise ValueError('Trace count mismatch')
    scores=evaluate(games)
    if scores!=summary['evaluation']: raise ValueError('Inconsistent evaluation')
    x=batch[:,6:]
    timing={}
    for name,mask in [('one_hit',x[:,2]>0),('over_two_hits',x[:,1]>.5)]:
        if mask.any():
            timing[name]=dict(count=int(mask.sum()),behaviour=float(batch[mask,5].mean()),
                candidate=float(sigmoid(x[mask]@model['actor']).mean()),
                reference=float(sigmoid(x[mask]@base['actor']).mean()))
    result=dict(job=summary['job'],reproduced=True,final_batch_attack_probability=timing,
                eval=scores)
    if delays:
        n=sum(d['sent'] for d in delays)
        result['reaction']=dict(games=len(delays),commands=n,
            cancelled=sum(d['cancelled'] for d in delays),min_ms=min(d['min_ms'] for d in delays),
            mean_ms=sum(d['mean_ms']*d['sent'] for d in delays)/n,
            max_ms=max(d['max_ms'] for d in delays),
            by_type={k:sum(d['counts'].get(k,0) for d in delays) for k in ('attack','move','wait')})
    return result


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))
