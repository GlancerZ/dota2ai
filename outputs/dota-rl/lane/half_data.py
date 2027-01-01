"""Compare one mirrored training pair with both pairs on untouched evaluation states."""
import json
import sys
from pathlib import Path
import numpy as np
from ppo import check, sigmoid, update


def compare(folder):
    summary=json.loads((folder/'summary.json').read_text())
    if not (summary['complete'] and len(summary['history'])==1 and summary['games_per_group']==4
            and summary.get('reaction_ms') and 'evaluation' in summary):
        raise ValueError('Expected a finished four-game, single-update paired evaluation with reaction delay')
    model=check(json.loads((folder/'start.json').read_text()))
    seed=summary['seed']+1009*model['updates']
    with np.load(folder/'train-00.npz',allow_pickle=False) as f:
        data=f['data']
    x=[]
    for i in range(2):
        with np.load(folder/('eval-%02d.npz'%i),allow_pickle=False) as f:
            x.append(f['data'][:,6:])
    x=np.vstack(x)
    full,_=update(model,data,False,seed)
    ref=json.loads((folder/'reference.json').read_text())
    np.testing.assert_allclose(full['actor'],ref['actor'],atol=1e-8)
    p=sigmoid(x@full['actor'])
    start=sigmoid(x@model['actor'])
    results=[]
    for pair in (0,1):
        # Keep complete episodes together. Use the same positions on opposite sides.
        train=data[data[:,0]//20==pair]
        if len(set(train[:,0]))!=20: raise ValueError('Missing heroes from a mirrored pair')
        half,_=update(model,train,False,seed)
        diff=np.abs(sigmoid(x@half['actor'])-p)
        results.append(dict(pair=pair,samples=len(train),mean_abs_gap_pp=float(100*diff.mean()),
                            p95_gap_pp=float(100*np.percentile(diff,95)),
                            one_hit_gap_pp=float(100*diff[x[:,2]>0].mean())))
    return dict(job=summary['job'],full_samples=len(data),evaluation_states=len(p),
                start_to_full_gap_pp=float(100*np.abs(start-p).mean()),half=results)


if __name__=='__main__':
    print(json.dumps([compare(Path(folder)) for folder in sys.argv[1:]],indent=2))
