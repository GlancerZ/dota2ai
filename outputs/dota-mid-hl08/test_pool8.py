"""No engine launches or writes to live records. Check pool assignments and isolation."""
import copy,collections,json
import pool8 as p
import journal8 as j
def verify():
    base=p.base
    assert len(base.EVAL)==40
    counts=collections.Counter()
    for k in range(1,376):
        ordinary=base.cases(k)
        if k in base.EVAL:assert p.cases(k,True)==base.cases(k,True)
        if k<p.FIRST:
            assert p.cases(k)==ordinary
            continue
        choices=[f'ck{i:04}' for i in range(k-2,0,-1)]
        keys=p.choose(k,choices,list(p.LEGACY))
        assert 'ck0000' not in keys and j.model(k-1).stem not in keys
        games=p.assign(copy.deepcopy(ordinary),k,keys,dict.fromkeys(keys,'sample'))
        assert sorted(g['match'] for g in p.order(games))==[g['match'] for g in ordinary]
        learners=[];opponents=[]
        for g,old in zip(games,ordinary):
            for key in ('seed','block','match','duration'):assert g[key]==old[key]
            assert [x['hero'] for x in g['sides']]==[x['hero'] for x in old['sides']]
            if 'opponent' in g:
                L=g['learner']
                assert p.eligible(g,L) and not p.eligible(g,1-L)
                learners.append(g['sides'][L]['hero']);opponents.append(g['sides'][1-L]['hero'])
                counts['pool']+=1
                if g['sides'][0]['hero']==g['sides'][1]['hero']:counts['mirrors']+=1
                dummy=dict(case=g,count=2,samples=[dict(seat=i,time=400) for i in [0,1]])
                assert p.filter_training(dummy)['samples']==[dict(seat=L,time=400)]
                assert dummy['late']==dummy['excluded']==dummy['count']==1
            else:
                assert g==old
                counts['self']+=1
        for arm in [learners,opponents]:
            assert len(arm)==20 and set(arm)==set(p.BOTS) and max(collections.Counter(arm).values())<=4
        for x,y in zip(games[::2],games[1::2]):
            if 'opponent' in x:
                assert x['opponent']==y['opponent'] and x['learner']+y['learner']==1
                assert x['sides'][x['learner']]['hero']==y['sides'][y['learner']]['hero']
    assert counts==dict(pool=7460,self=22380,mirrors=1492)
    print('373 schedules + all fixed eval checks OK',counts)
    for n in range(1,8):
        roles=['a01','a02'][:min(n,2)]
        current=[f'ck{i:04}' for i in range(n-2,0,-1)]
        a=p.choose(10,current,roles)
        assert len(a)==10 and set(a)<=set(current+roles)
        assert a==p.choose(10,current,roles)
    print('small pool, both seats and late-sample filtering OK')
if __name__=='__main__':verify()
