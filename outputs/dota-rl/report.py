"""Aggregate once per step to avoid writing per-frame data to Lustre."""
import json
import math
import os
from pathlib import Path
import socket
import sys
import tarfile

def summarize(rows, cores, count, mode):
    cpus = [i for r in rows for i in r['affinity']]
    ports = [p for r in rows for p in r['ports']]
    ok = (len(rows) == count and all(r['ok'] and len(r['affinity']) == cores for r in rows)
          and len(set(cpus)) == count*cores and len(set(ports)) == count)
    result = dict(ok=ok, slots=count, cores_per_game=cores,
                  allocated_mib=count*cores*4000, success=sum(r['ok'] for r in rows))
    if ok and mode != 'check':
        # PSS splits shared libraries and cached mappings between processes.
        # Use the largest sampled per-process peak, not the mean, as a sizing hint.
        pss = [r.get('engine_peak_pss_mib', 0)+r.get('monitor_peak_pss_mib', 0) for r in rows]
        rss = [r['engine_peak_rss_mib']+r.get('monitor_peak_rss_mib', 0) for r in rows]
        mem = max(pss) if all(pss) and all(r.get('engine_peak_pss_mib') for r in rows) else max(rss)
        budget = math.ceil(mem*1.20/64)*64
        result.update(game_seconds_per_core_second=sum(r['realtime_x'] for r in rows)/(count*cores),
                      cgroup_step_peak_including_cache_mib=max(r.get('step_memory_high_mib', 0) for r in rows) or None,
                      active_engine_cores_per_game=sum(r.get('play_cpu_cores',0) for r in rows)/count,
                      active_disk_read_mib=sum(r.get('play_disk_read_mib',0) for r in rows),
                      peak_rss_mib=max(rss), sampled_peak_pss_mib=max(pss),
                      sizing_mib_with_20pct=budget, fits_with_margin=budget<=4000*cores,
                      theoretical_slots_at_sampled_memory=min(192//cores,768000//max(1,budget)),
                      mean_engine_cpu_percent=100*sum(r['engine_cpu_s'] for r in rows)/
                                              (cores*sum(r['elapsed_s'] for r in rows)),
                      min_sample_s=min(r['sample_s'] for r in rows),
                      min_game_seconds=min(r['game_s'] for r in rows))
    result['workers'] = rows
    return result


def main():
    c, n = map(int, sys.argv[1:])
    mode = os.environ['DRL_MODE']
    folder, out = Path(os.environ['DRL_TMP'])/('c%d'%c), Path(os.environ['DRL_OUT'])
    rows = [json.loads(f.read_text()) for f in sorted(folder.glob('slot*/result.json'))]
    report = summarize(rows,c,n,mode)
    tails = list(folder.glob('slot*/tail.txt'))
    if tails:
        with tarfile.open(out/('tails-%dc.tar.gz'%c),'w:gz') as archive:
            for f in tails:
                archive.add(f, arcname=f.parent.name+'.txt')
    dest = out/'summary.json'
    data = json.loads(dest.read_text()) if dest.exists() else dict(
        mode=mode, node=socket.gethostname(), job=os.environ['SLURM_JOB_ID'], steps={})
    data['steps'][str(c)] = report
    data['storage'] = os.environ.get('DRL_IO')
    data['speed_target'] = int(os.environ['DRL_SPEED'])
    if mode in ('pilot','compare') and set(data['steps']) == {'1','2','3'}:
        valid = [s for s in data['steps'].values()
                 if s['ok'] and s['fits_with_margin'] and s['min_sample_s'] >= .95*int(os.environ['DRL_SEC'])]
        if len(valid)==3:
            best = max(valid, key=lambda x: x['game_seconds_per_core_second'])
            data['candidate_cores_per_game'] = best['cores_per_game']
            print('Short sample only. Candidate cores/game:', data['candidate_cores_per_game'])
    dest.write_text(json.dumps(data, indent=2)+'\n')
    print({k:v for k,v in report.items() if k!='workers'})
    for r in rows:
        if mode=='check' or not r['ok']:
            print('slot',r['rank'], 'affinity',r['affinity'],r.get('check',r.get('error','')))
    return 0 if report['ok'] else 1

if __name__ == '__main__':
    sys.exit(main())
