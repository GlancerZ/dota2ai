"""Use Slurm's actual allocated wall time, including preparation and teardown."""
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys


def metrics(reports, job, cpus, elapsed):
    if not reports or min(cpus, elapsed) <= 0:
        raise ValueError('No complete measurements or invalid accounting data')
    workers = []
    for report in reports:
        if (str(report['job']) != job or report['mode'] not in ('sample', 'run')
                or len(report['steps']) != 1):
            raise ValueError('Use a completed sample or run job with just one configuration')
        step = next(iter(report['steps'].values()))
        if (not step['ok'] or len(step['workers']) != step['slots']
                or step['slots']*step['cores_per_game'] != cpus):
            raise ValueError('Incomplete results or allocation mismatch')
        workers.extend(step['workers'])
    if not all(w['ok'] and w['sample_s'] > 0 and w['game_s'] > 0 for w in workers):
        raise ValueError('Missing valid gameplay measurements')
    game = sum(w['game_s'] for w in workers)
    active = sum(w['cores'] * w['sample_s'] for w in workers)
    disk = [w.get('play_disk_read_mib') for w in workers]
    return dict(job=job, waves=len(reports), matches=len(workers), cpus=cpus,
                elapsed_s=elapsed, allocated_core_hours=cpus*elapsed/3600,
                measured_game_s=game, gameplay_s_per_core_s=game/active,
                end_to_end_game_s_per_core_s=game/(cpus*elapsed),
                measured_play_share_pct=100*active/(cpus*elapsed),
                median_engine_startup_s=statistics.median(w['startup_s'] for w in workers),
                max_engine_startup_s=max(w['startup_s'] for w in workers),
                play_disk_read_mib=sum(disk) if None not in disk else None)


def main(job):
    if not re.fullmatch('[0-9]+', job):
        raise ValueError('usage: ./submit stats JOB_ID')
    folder = Path(os.environ['DRL_BASE'])/'runs'/job
    stage = json.loads((folder/'staging.json').read_text())
    dirs = sorted(folder.glob('wave-*')) or [folder]
    reports = [json.loads((d/'summary.json').read_text()) for d in dirs]
    query = ['sacct', '-X', '-P', '-n', '--format=JobIDRaw,State,AllocCPUS,ElapsedRaw', '-j', job]
    result = subprocess.check_output(query, text=True)
    rows = [line.split('|') for line in result.splitlines() if line.startswith(job+'|')]
    if len(rows) != 1 or rows[0][1] != 'COMPLETED':
        raise ValueError('No unique COMPLETED Slurm record found for this job')
    report = metrics(reports, job, int(rows[0][2]), int(rows[0][3]))
    report.update(storage=stage['mode'], copy_stage_s=stage['staging_s'])
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    try:
        main(sys.argv[1] if len(sys.argv)==2 else '')
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
