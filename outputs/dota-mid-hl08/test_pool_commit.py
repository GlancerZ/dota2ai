"""Integration test with deterministic artificial choices and ephemeral storage, no live writes."""
from pathlib import Path
import tempfile,random,copy
import pool8 as pool
import journal8 as j
from field8 import init,sha
import numpy as np
def main():
    actors=init()
    with tempfile.TemporaryDirectory(prefix='pool_check_') as tmp:
        prev=j.START
        j.ROOT=Path(tmp)
        pool.DIR=j.ROOT/'pool'
        j.MODELS=j.ROOT/'checkpoints';j.HIST=j.ROOT/'history';j.CACHE=j.ROOT/'pending'
        j.init_dirs()
        j.atomic(j.ROOT/'run.json', j.encode({'test': True}))
        # Build the legacy opponent registry from shipped inputs, even on a clean checkout.
        j.atomic(j.ROOT/'pool8.py', Path(pool.__file__).read_bytes())
        pool.ROOT=j.ROOT
        pool.setup()
        w=j.json.loads(prev.read_bytes())
        for k in [1,2]:
            w['out_bias'][0]+=.125
            j.atomic(j.model(k),j.encode(w))
            j.atomic(j.report(k,False),j.encode(dict(checkpoint_sha=sha(j.model(k).read_bytes()))))
        chunk=pool.cases(3)
        assert chunk==pool.cases(3)
        parent=sha(j.model(2).read_bytes())
        assert len(pool.presentation(3,False,chunk,actors))==4
        rng=random.Random(104)
        for g in chunk:
            rows=[];xs=[]
            for p in (0,1):
                row=dict.fromkeys('lh5 dn5 verified_lh deny gold xp netgold netxp kills deaths water power observer sentry removed hurt1'.split(),1)
                row.update(hero=g['sides'][p]['hero'],policy=g['sides'][p]['policy'])
                rows.append(row)
                for a in range(5):
                    x=[rng.random() for _ in range(32)]
                    h=np.tanh(np.asarray(w['hidden_weight'])@x+w['hidden_bias'])
                    y=h@np.asarray(w['out_weight'][a])+w['out_bias'][a]
                    v=.04+.92/(1+np.exp(-y))
                    xs.append(dict(game=g['match'],hero=row['hero'],seat=p,time=310,head=a,prob=v if pool.eligible(g,p) else -42,x=x,reward=rng.random(),action=int(rng.random()<v)))
            rec=dict(case=g,model=parent,rows=rows,wall=1,count=10,late=10,samples=xs)
            if 'opponent' in g:
                pool.filter_training(rec)
                rec['actor_error']=[0.,0.]
                assert len(rec['samples'])==5 and all(s['prob']>=0 for s in rec['samples'])
            j.save_record(rec)
        target=next(g for g in chunk if 'opponent' in g)
        altered=copy.deepcopy(target);altered['opponent_sha']='bad'
        try:pool.check_record(altered,parent)
        except AssertionError:pass
        else:raise ValueError('changed opponent accepted')
        r=pool.commit(3,False,chunk,actors)
        assert r['decisions']==700 and r['excluded']==100 and r['train']['overall']['n']==140
        assert not list(j.CACHE.iterdir()) and j.model(3).exists() and j.report(3,False).exists()
        print('offline test passed: 80 games, 140 learner seats, 20 held out, restored pinned opponents, PPO, checkpoint, cleanup')
if __name__=='__main__':main()
