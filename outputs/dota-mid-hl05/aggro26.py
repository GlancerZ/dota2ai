"""Recheck the high-variance Ember result. Three arms face identical opponent policies.
Only the minimum time between attempts differs between trial and limited."""
from champions import *
from scripts.pull import augment
from scripts.race import edit
from profile5 import events,table
from statistics import mean
def generate(base,h,source,options):
    a=retrieve(base)
    s=configuration(a['source'])
    if 'cfg.pullGap' not in s:s=augment(s)
    if options.get('pullRanged'):
        s=edit(s,'if cfg.pull and not ranged and t-drawAt>', 'if cfg.pull and (not ranged or cfg.pullRanged) and t-drawAt>')
        s=edit(s,'and fd>range+94','and fd>(cfg.pullRanged and 392 or (range+94))')
    freeze(HERE/'policies'/(source+'.lua'),s)
    return change(a,[h],source=source,pull=True,**options)
def policy(base,tag,h,**opts):
    return snapshot_actor(tag,generate(base,h,'code_'+tag,opts),'Observe aggro during short move/attack commands on '+h,[base])
def plan(heroes,foes,arms,seed,rounds):
    assert len(arms)>1 and len(set(arms))==len(arms) and 'reference' in arms
    games=[];j=0
    for block in range(rounds):
        for h in heroes:
            for foe in foes:
                if h==foe:continue
                for role in arms:
                    games.append(fixture(h,foe,role,'rival',seed+len(games),j))
                    games.append(fixture(foe,h,'rival',role,seed+len(games),j))
                j+=1
    random.Random(seed).shuffle(games)
    return games
def evaluate(label):
    raw=rows(label);t=[];sessions=[]
    for r,d in events(raw):
        if r['policy']=='rival':continue
        p=r['seat'];q=d[p,'V5_DRAW'];ok=d[p,'V5_DRAWN']
        away=sum(float(x[5])**2+float(x[6])**2>3650**2 for x in d[p,'CS_L'] if int(x[0])>=245)
        u=dict(match=r['match'],hero=r['hero'],seat=p,policy=r['policy'],opponent=r['opponent'],
            attempts=len(q),drawn=sum(int(x[2])>0 for x in ok),n_creeps=sum(int(x[2]) for x in ok),
            time_away=round(away*32/30,2),grade=round(grade(r),3))
        u.update({k:r[k] for k in ['lh','deny','lh3','opp_lh','xp','netgold','netxp','deaths','health','hurt1','hurt2','hurt3']})
        t.append(u)
    table(t,'policy','attempts drawn n_creeps lh deny opp_lh netgold netxp hurt1 hurt2 hurt3 time_away deaths grade')
    write_csv(BASE/label/'aggro.csv',t)
    for arm in sorted({q['policy'] for q in t}-{'reference'}):
        g=[dict(q,policy='trial' if q['policy']==arm else 'reference') for q in raw if q['policy'] in (arm,'reference')]
        output=compare_as(g,arm)
        write_csv(BASE/label/(arm+'_controlled.csv'),output)
        sessions.extend(dict(arm=arm,**r) for r in output if r['group']=='all')
    write_csv(BASE/label/'effects.csv',sessions)
    return t
def trial(base='pair_time',label='ember26',seed=120000000,n=6):
    h='ember_spirit'
    actors=dict(reference=retrieve(base),rival=retrieve(base))
    actors['trial']=policy(base,label+'fast',h,pullGap=6.)
    actors['limited']=policy(base,label+'slow',h,pullGap=12.)
    check(actors)
    g=plan([h],RANGED,['reference','trial','limited'],int(seed),int(n))
    run(label,g,actors)
    return evaluate(label)
def ranged(base='pair_time',label='puck26',seed=121000000,n=8):
    p=retrieve(base);h='puck'
    q=policy(base,label,h,pullRanged=True,pullGap=8.,pullLife=.50)
    check(dict(base=p,trial=q))
    contrast(label,p,q,[h],['nevermore','windrunner'],int(seed),int(n))
    return evaluate(label)
def test():
    g=plan(['ember_spirit'],RANGED,['reference','trial','limited'],120000000,6)
    assert len(g)==108 and len(set(x['seed'] for x in g))==108
    a=generate('pair_time','ember_spirit','code_ember26fast',dict(pullGap=6.))
    b=generate('pair_time','puck','code_puck26',dict(pullRanged=True,pullGap=8.,pullLife=.50))
    check(dict(left=a,right=b))
if __name__=='__main__':
    for option in sys.argv[1:]:
        k,*args=option.split(':');{'test':test,'trial':trial,'ranged':ranged,'evaluate':evaluate}[k](*args)
