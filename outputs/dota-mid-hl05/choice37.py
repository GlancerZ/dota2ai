"""Randomized self-play at a single disputed auto-attack opportunity per tracked creep.
Precommitted coin streams for both seats. Outcomes come from ordinary in-game deaths
and never influence a running game. All actions go through the same eight-tick queue.
This intervention is conditional on reaching a window, not a whole-policy estimate.
"""
from champions import *
from scripts import choice
from verify import LuaRuntime
from forensics import games
from score import teamclock
from collections import Counter,defaultdict
import csv,random,contextlib,sys,math,gzip
import numpy as np

def design(base,tag,seed,n):
    rng=random.Random(526073+int(seed))
    p=retrieve(base);name='random_'+tag
    s=choice.augment(configuration(p['source']))
    LuaRuntime().compile(s)
    freeze(HERE/'policies'/(name+'.lua'),s)
    cases=[];cfg={}
    for case in allpairs('a','b',int(seed),int(n)):
        for seat,side in enumerate(case['sides']):
            role='r%04d_%d'%(len(cases),seat)
            text=''.join(str(rng.randrange(2)) for i in range(192))
            # The arena supplies the same actor to either side under a new label.
            # Enable the independent server event observer for the post-game join.
            cfg[role]=alter(change(p,source=name),exploreChoice=text,collect=True)
            side['policy']=role
        cases.append(case)
    assert len({q['config']['exploreChoice'] for q in cfg.values()})==len(cases)*2
    subset={k:cfg[k] for k in list(cfg)[:2]}
    check(subset)
    return cases,cfg

def collect(base='paired_air',tag='choice37',seed=137000000,n=6):
    cases,cfg=design(base,tag,seed,n)
    (BASE/tag).mkdir(exist_ok=True)
    with (BASE/tag/'play.log').open('a') as log,contextlib.redirect_stdout(log):
        run(tag,cases,cfg)
    return parse(tag)

def parse_one(m,rows,data,plan):
    index=defaultdict(list);deaths=defaultdict(list);tally=Counter()
    for x in data[-1,'OB_FRAME']:
        tick,eid,team,h,px,py=map(int,x)
        index[tick,team].append((eid,h,px,py))
    for who in (-1,0,1):
        for x in data[who,'OB_END']:
            t,eid,tm=float(x[0]),int(x[1]),int(x[2])
            deaths[eid,tm].append((t,who))
    for end in deaths.values():end.sort()
    out=[]
    for p in (0,1):
        r=rows[p];start=teamclock(data,p)
        tape=plan['configs'][r['policy']]['config']['exploreChoice']
        selected={(int(x[0]),int(x[2])) for x in data[p,'CS_Q'] if x[1] in ['5','6']}
        touched=set()
        for i,z in enumerate(data[p,'V5_WINDOW']):
            step,uid,k,n,arm,x,y,h=map(int,z[:8]);features=list(map(float,z[8:]))
            assert n==i+1 and arm==int(tape[i]) and k in [5,6] and uid not in touched
            touched.add(uid)
            assert len(features)==len(choice.fields) and features[1]==int(k==6)
            assert arm==int((step,uid) in selected),(m['match'],p,step,arm)
            t=start+step*4/30;tick=round(t*30);team=(3-p if k==5 else 2+p)
            # Match on state at the observation, prior to the queued action. Resolve
            # only uniquely supported entities. The assignment must not drive the join.
            nearby={e for off in (0,1,-1) for e,h2,x2,y2 in index[tick+off,team]
                    if abs(h-h2)<=1 and (x-x2)**2+(y-y2)**2<=256}
            ident=next(iter(nearby)) if len(nearby)==1 else None
            end=next(((td,a) for td,a in deaths.get((ident,team),[]) if t<td<=min(t+10,start+m['duration'])),None)
            reason='use'
            if not ident:reason='ambiguous'
            elif t+4>start+m['duration']:reason='end'
            # Preserve trials even if the creep survived. A censored reward cannot
            # be filled with later kill information from another creep.
            own=int(bool(end and end[1]==p and end[0]<=t+4))
            other=int(bool(end and end[1]==1-p and end[0]<=t+4))
            extra=0;conceded=0
            for unit,dead in deaths.items():
                if unit==(ident,team):continue
                for td,who in dead:
                    if t+.267<td<=t+2.15:
                        if who==p:extra+=1.0 if unit[1]==3-p else .35
                        if who==1-p:conceded+=1.0 if unit[1]==2+p else .35
            reward=own-(.32 if k==5 else .69)*other+.30*extra-.125*conceded
            row=dict(match=m['match'],seat=p,hero=r['hero'],opponent=r['opponent'],step=step,uid=uid,kind=k,
                arm=arm,entity=ident,status=reason,ours=own,theirs=other,alive4=int(not end or end[0]>t+4),
                reward=round(reward,5),follow=extra,conceded=conceded)
            row.update(zip(choice.fields,features));out.append(row)
    return out
def parse(tag):
    folder=BASE/tag
    assert not tag.startswith(('exam','stress','extended'))
    plan=json.loads((folder/'plan.json').read_text())
    assert (folder/'summary.csv').exists()
    results=[];n=0
    for m,r,d in games(tag):
        a=parse_one(m,r,d,plan)
        results.extend(a);n+=1
    assert n==len(plan['cases']) and len(results)>n*3,(n,len(results))
    with gzip.open(folder/'windows.csv.gz','wt') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    count=Counter(q['status'] for q in results)
    print(tag,n,'windows',len(results),count,'coin',round(sum(x['arm'] for x in results)/len(results),4))
    assert count['ambiguous']<.05*len(results)
    for k in (5,6):
        for base in (0,1):
            sel=[r for r in results if r['status']=='use' and r['kind']==k and r['base']==base]
            print(k,base,len(sel),[(a,round(sum(q)/len(q),4)) for a in (0,1) if (q:=[v['ours'] for v in sel if v['arm']==a])])
    return results

def test():
    from combine35 import mix,MODULES
    cases,cfg=design('paired_air','pilot37',138000000,1)
    assert len(cases)==60
    s=mix(configuration('code_flight14'),set(MODULES.values()))
    for formula in [None,'local function preferAttack(x) return 0 end']:
        text=choice.augment(s,formula)
        LuaRuntime().compile(text)
        print('choice compile',len(text))
    assert all(assign(cfg[z['policy']],z['hero'])['collect'] for m in cases for z in m['sides'])
if __name__=='__main__':
    for op in sys.argv[1:]:
        fn,*args=op.split(':')
        {'test':test,'games':collect,'parse':parse}[fn](*args)
