"""Stage once, run native Lua actors in isolation and update on this node only."""
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import time
import numpy as np
from ppo import check, initial, save_json, update, check_batch, D

HERE=Path(__file__).resolve().parent
POOL=json.loads((HERE/'pool.json').read_text())
ROLES={hero:i for i,pair in enumerate(POOL['roles'],1) for hero,count in pair}
if len(ROLES)!=10 or any(not re.fullmatch('[a-z_]+',k) for k in ROLES):
    raise ValueError('Expected ten distinct hero names')


def schedule(seed, n, horizon, model, reference=None):
    rng=random.Random(seed)
    plans=[]
    for pair in range(n//2):
        draft={2:[],3:[]}
        for row in POOL['roles']:
            side=rng.randrange(2)
            for team in (2,3):
                draft[team].append(row[side][0])
                side=1-side
        chosen=rng.choice([2,3])
        # Evaluation keeps each lineup on its side, switching policies in game two.
        # During training both teams use the same policy, so mirror the two lineups.
        for flip in range(2):
            team=5-chosen if flip else chosen
            opponent=reference if reference is not None else model
            rosters={t:list(draft[5-t if flip and reference is None else t]) for t in (2,3)}
            plans.append(dict(rosters=rosters,seed=1+(seed*131+pair*103)%100000000,
                              reaction=int(os.getenv('DRL_REACTION_MS','250')),
                              jitter=int(os.getenv('DRL_JITTER_MS','50')),
                              horizon=horizon,candidate=team,
                              weights={team:model['actor'],5-team:opponent['actor']}))
    return plans


def generate(folder, plan):
    folder.mkdir(parents=True)
    def array(values):
        return '{'+','.join(json.dumps(v,allow_nan=False) for v in values)+'}'
    def teams(d):
        return '{[2]='+array(d[2])+',[3]='+array(d[3])+'}'
    hero='local DRAFT='+teams(plan['rosters'])
    roles='{'+','.join('["%s"]=%d'%(name,i) for name,i in ROLES.items())+'}'
    bot='local CONFIG={roles=%s,weights=%s,stop=%d,seed=%d}'%(
        roles,teams(plan['weights']),plan['horizon'],plan['seed'])
    bot+='\nCONFIG.reaction=%d; CONFIG.jitter=%d\n'%(plan['reaction'],plan['jitter'])
    if plan.get('prime'): bot+='\nCONFIG.prime=true\n'
    bot+=(HERE/'reaction.lua').read_text()
    for fname,prefix in [('bot_generic.lua',bot),('hero_selection.lua',hero)]:
        (folder/fname).write_text(prefix+'\n'+(HERE/fname).read_text())
    (folder/'ability_item_usage_generic.lua').write_text('-- BOTCLOCK is handled in bot_generic.lua\n')


def timing(log,plan):
    delays=[]
    cancelled=0
    types={}
    for m in re.finditer(r'LANE_DELAY (\d+) (\w+) (\d+) ([0-9.]+) ([01])',log):
        kind,delay,age=m[2],int(m[3]),float(m[4])
        if not (plan['reaction']<=delay<=plan['reaction']+plan['jitter']):
            raise ValueError('Reaction outside configured range')
        if m[5]=='0':
            cancelled+=1
            continue
        if age+1e-4<delay: raise ValueError('Command issued before reaction deadline')
        delays.append(age)
        types[kind]=types.get(kind,0)+1
    if not delays: raise ValueError('Missing command timing data')
    return dict(sent=len(delays),cancelled=cancelled,counts=types,
                min_ms=min(delays),mean_ms=float(np.mean(delays)),
                p50_ms=float(np.median(delays)),p95_ms=float(np.percentile(delays,95)),
                max_ms=max(delays))


def parse(log, plan, index):
    events={i:[] for i in range(10)}
    ends={}
    starts={}
    identity={}
    for line in log.splitlines():
        m=re.search(r'LANE_(START|STEP|END) (.*)',line)
        if not m: continue
        fields=m[2].split()
        i,t,name=int(fields[0]),int(fields[1]),fields[2]
        if (i not in events or t not in (2,3) or name not in plan['rosters'][t]
                or i in ends or identity.setdefault(i,(t,name))!=(t,name)):
            raise ValueError('Unexpected hero, team or repeated terminal event: '+line)
        now,hits=float(fields[3]),int(fields[4])
        if m[1]=='START':
            if i in starts: raise ValueError('Repeated start')
            starts[i]=now
        elif i not in starts:
            raise ValueError('Missing start')
        elif m[1]=='END':
            if not plan['horizon']<=now<plan['horizon']+3: raise ValueError('Invalid horizon')
            ends[i]=(now,hits)
        else:
            if len(fields)!=7+D: raise ValueError('Incomplete trace: '+line)
            events[i].append([now,hits,*map(float,fields[5:])])
    if len(ends)!=10 or len(set(identity.values()))!=10:
        raise ValueError('Need ten distinct terminal reports, got '+str(identity))
    if max(starts.values())-min(starts.values())>2:
        raise ValueError('Desynchronized heroes: '+str(starts))
    rows=[]
    scores={2:0,3:0}
    heroes={}
    for i in range(10):
        t,hero=identity[i]
        scores[t]+=ends[i][1]
        heroes[hero]=dict(team=t,hits=ends[i][1],decisions=len(events[i]))
        for j,(now,hits,*rest) in enumerate(events[i]):
            next_t,next_hits=(events[i][j+1][:2] if j+1<len(events[i]) else ends[i])
            rows.append([10*index+i,now,next_t-now,next_hits-hits,*rest])
    return rows,dict(start_times=starts,heroes=heroes,team_hits=scores,candidate_team=plan['candidate'],
                     decisions=len(rows),total_hits=sum(scores.values()))


def run_group(root,out,label,plans):
    start=time.monotonic()
    cache=root/'lane-plans'
    slots=root/'c1'
    slots.mkdir()
    for i,p in enumerate(plans): generate(cache/str(i),p)
    save_json(out/(label+'-plans.json'),plans)
    print(label,'launching',len(plans),'matches',flush=True)
    result=subprocess.run(['srun','--exact','--nodes=1','--ntasks='+str(len(plans)),
        '--cpus-per-task=1','--cpu-bind=cores','--kill-on-bad-exit=1',
        '/bin/bash',str(root/'isolated.sh'),'1'])
    summaries=[]
    traces=[]
    cpus=set()
    try:
        result.check_returncode()
        for i,plan in enumerate(plans):
            slot=slots/('slot%03d'%i)
            rec=json.loads((slot/'result.json').read_text())
            if not rec['ok'] or rec['end']!='lane horizon' or rec['interfaces']!=['lo'] or len(rec['affinity'])!=1:
                raise RuntimeError('Incomplete rollout or failed isolation')
            cpus.update(rec['affinity'])
            log=(slot/'console.log').read_text(errors='replace')
            data,summary=parse(log,plan,i)
            summary['reaction']=timing(log,plan)
            summary.update(runtime=rec)
            summaries.append(summary)
            traces.extend(data)
        if len(cpus)!=len(plans): raise RuntimeError('Overlapping CPU assignment')
        matrix=np.array(traces,float)
        check_batch(matrix)
        if not any(s['total_hits'] for s in summaries):
            raise RuntimeError('Zero actual last hits across all games')
        save_json(out/(label+'-games.json'),summaries)
        np.savez_compressed(out/(label+'.npz'),data=matrix)
        print(label,'decisions',len(traces),'hits',[s['total_hits'] for s in summaries],
              'elapsed',round(time.monotonic()-start,1),flush=True)
        shutil.rmtree(slots)
        shutil.rmtree(cache)
        return matrix,summaries
    except Exception:
        for file in sorted(slots.glob('slot*/console.log'))[:4]:
            raw=file.read_text(errors='replace').splitlines()
            errors=[line for line in raw if re.search('LANE_WRONG_PICK|LANEDRAFT|Error|lua:|stack traceback|Script Runtime',line)]
            (out/(label+'-'+file.parent.name+'.log')).write_text('\n'.join(errors[:60]+raw[-90:])[-65536:])
        raise


def evaluate(games):
    scores=[]
    for g in games:
        t=g['candidate_team']
        scores.append([g['team_hits'][t],g['team_hits'][5-t]])
    x=np.array(scores)
    delta=x[:,0]-x[:,1]
    pairs=delta.reshape(-1,2).sum(1)
    return dict(candidate_vs_reference=scores,improved_hits=int(x[:,0].sum()),
                reference_hits=int(x[:,1].sum()),mean_delta=float(delta.mean()),
                paired_differences=pairs.tolist(),pairs_won=int((pairs>0).sum()),
                pairs_tied=int((pairs==0).sum()),pairs_lost=int((pairs<0).sum()))


def main():
    env=os.environ
    root=Path(env['DRL_TMP'])
    out=Path(env['DRL_OUT'])
    if root.resolve()!=Path.cwd().resolve() or not env.get('SLURM_JOB_ID'):
        raise RuntimeError('Launch via ./submit lane')
    n,seconds,seed,rounds=[int(env[k]) for k in ('SLURM_NTASKS','DRL_SEC','DRL_SEED','DRL_UPDATES')]
    resume=env.get('DRL_RESUME')
    model=check(json.loads(Path(resume).read_text())) if resume else initial()
    balance=env.get('DRL_BALANCE','1')=='1'
    train_only=env.get('DRL_TRAIN_ONLY','0')=='1'
    report=dict(mode='lane',job=env['SLURM_JOB_ID'],seed=seed,seconds=seconds,games_per_group=n,balance=balance,
                pool=POOL,history=[],complete=False,selected='reference',train_only=train_only)
    save_json(out/'start.json',model)
    # Initial assets may arrive after the horn on cold shared storage. Run a
    # single isolated priming game, then discard it before collecting any data.
    seed_plan=schedule(seed,2,seconds,model)[0]
    report.update(reaction_ms=seed_plan['reaction'],jitter_ms=seed_plan['jitter'])
    prime=root/'lane-plans'
    generate(prime/'0',dict(seed_plan,prime=True))
    (root/'c1').mkdir()
    print('Priming the selected heroes, no training samples',flush=True)
    env_prime=dict(os.environ,DRL_MODE='prime')
    cmd=['srun','--exact','--nodes=1','--ntasks=1','--cpus-per-task=1','--cpu-bind=cores',
         '/bin/bash',str(root/'isolated.sh'),'1']
    result=subprocess.run(cmd,env=env_prime)
    slot=root/'c1/slot000'
    if (slot/'result.json').exists():
        shutil.copyfile(slot/'result.json',out/'prime.json')
    if result.returncode and (slot/'tail.txt').exists():
        shutil.copyfile(slot/'tail.txt',out/'prime.log')
    result.check_returncode()
    shutil.rmtree(root/'c1')
    shutil.rmtree(prime)
    print('Priming complete',flush=True)
    for i in range(rounds):
        current=seed+model['updates']*1009
        plans=schedule(current,n,seconds,model)
        data,games=run_group(root,out,'train-%02d'%i,plans)
        base,base_stats=update(model,data,False,current)
        if not train_only:
            candidate,stats=update(model,data,True,current,balance)
            save_json(out/('policy-%02d.json'%i),candidate)
            save_json(out/'policy.json',candidate)
        model=base
        report['history'].append(dict(update=model['updates'],candidate=None if train_only else stats,reference=base_stats,
            games=len(games),last_hits=sum(g['total_hits'] for g in games)))
        save_json(out/'reference.json',base)
        save_json(out/'selected.json',base)
        save_json(out/'summary.json',report)
        print('update',report['history'][-1],flush=True)
    if train_only:
        report.update(complete=True)
        save_json(out/'summary.json',report)
        return
    # Both branches start their final update from the same policy and the same data.
    evaluation=[]
    for wave in range(2):
        plans=schedule(current+500000+wave,n,seconds,candidate,base)
        _,games=run_group(root,out,'eval-%02d'%wave,plans)
        evaluation.extend(games)
    report.update(complete=True,evaluation=evaluate(evaluation))
    save_json(out/'summary.json',report)
    print('paired evaluation',report['evaluation'],flush=True)


if __name__=='__main__':
    handles=[]
    if os.environ.get('DRL_MAPPED')=='1' and os.environ.get('DRL_IO')=='shared':
        from cache import hold_assets
        handles=hold_assets()
    try:
        main()
    finally:
        for handle in handles: handle.close()
