"""One Slurm task drives one private CPU-only bot match on the allocated cores."""
import json
import os
from pathlib import Path
import resource
import re
import signal
import socket
import subprocess
import sys
import time
import traceback

from setup import BIN, runtime_env

CLOCK = time.monotonic

CLOCK_RECORD = re.compile(rb'BOTCLOCK (\d+) (\d+) (-?[0-9.]+) (\d+)')

def sanity(game, env, ports, record):
    for file in (game/BIN/'dota2', game/BIN/'libengine2.so', game/'dota'/BIN/'libserver.so',
                 game.parent/'.steam/sdk64/steamclient.so'):
        result = subprocess.run(['/usr/bin/ldd', str(file)], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, timeout=15)
        if 'not found' in result.stdout or result.returncode:
            raise RuntimeError(result.stdout)
    if not CLOCK_RECORD.fullmatch(b'BOTCLOCK 2 5 5.033 1'):
        raise RuntimeError('Lua clock parser self-test failed')
    record['check'] = 'dynamic libraries, isolated network and private paths'


def step_memory(record):
    """Read aggregate Slurm step memory including shared pages and file cache."""
    try:
        group = Path("/stats")
        for name in ('memory.current', 'memory.peak'):
            if (group/name).exists():
                value = int((group/name).read_text())/1048576
                record['step_memory_high_mib'] = max(value, record.get('step_memory_high_mib', 0))
    except (StopIteration, OSError, ValueError):
        pass


def sample(pid, record):
    step_memory(record)
    for name, file in [('engine', pid), ('monitor', 'self')]:
        try:
            for line in Path('/proc/{}/status'.format(file)).read_text().splitlines():
                k = line.split(':', 1)[0]
                if k in ('VmHWM', 'VmRSS'):
                    key = name+'_peak_rss_mib'
                    record[key] = max(record.get(key, 0), int(line.split()[1])/1024)
            for line in Path('/proc/{}/smaps_rollup'.format(file)).read_text().splitlines():
                if line.startswith('Pss:'):
                    key = name+'_peak_pss_mib'
                    record[key] = max(record.get(key, 0), int(line.split()[1])/1024)
        except (OSError, ValueError):
            pass


def counters(pid):
    stats = Path('/proc/{}/stat'.format(pid)).read_text().rsplit(')',1)[1].split()
    cpu = sum(map(int, stats[11:13]))/os.sysconf('SC_CLK_TCK')
    io = dict(line.split(': ') for line in Path('/proc/{}/io'.format(pid)).read_text().splitlines())
    return cpu, int(io['read_bytes']), int(io['rchar'])


def signout(log, record):
    with log.open('rb') as f:
        f.seek(max(0, log.stat().st_size - 65536))
        match = re.search(rb'Match signout:\s*duration\s*=\s*(\d+).*?Winning team\s*=\s*(\d+)', f.read())
    if not match:
        return False
    record.update(end='signout', match_duration_s=int(match[1]), winning_team_raw=int(match[2]))
    return True


def play_clock(args, game, env, record, log):
    limit, pilot = int(os.environ['DRL_SEC']), record['mode'] in ('pilot','sample','compare')
    record.update(telemetry='Lua DotaTime', frames=[0,0], phase=[None,None], speed=int(os.environ['DRL_SPEED']))
    start = CLOCK()
    tick, info = start, start+60
    baseline = None
    lane = record['mode']=='lane'
    prime = record['mode']=='prime'
    ended = set()
    times = {}
    ids = set()
    previous = start
    with log.open('wb') as sink, log.open('rb') as reader:
        proc = subprocess.Popen(args, env=env, cwd=game, stdin=subprocess.DEVNULL, stdout=sink,
                                stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while True:
                now = CLOCK()
                if now >= tick:
                    tick = now+2
                    sample(proc.pid,record)
                    if log.stat().st_size > 128*1024**2:
                        raise RuntimeError('log exceeded 128 MiB')
                if record['rank']==0 and now>=info:
                    print('Lua clock elapsed %.1fs phases %s heroes %d game seconds %.1f' % (
                          now-start,record['phase'],len(ids),record.get('game_s',0)))
                    info=now+60
                for line in reader:
                    if lane:
                        if b'LANE_WRONG_PICK' in line or b'VScript Error' in line or b'Lua Error' in line:
                            raise RuntimeError(line[:200].decode(errors='replace'))
                        if b'LANE_END ' in line:
                            ended.add(int(line.split(b'LANE_END ',1)[1].split()[0]))
                            if len(ended)==10 and baseline:
                                record['end']='lane horizon'
                                return
                    if b'Match signout:' in line and baseline and signout(log,record):
                        return
                    m=CLOCK_RECORD.search(line)
                    if not m:
                        continue
                    team,stage,t,hero=int(m[1]),int(m[2]),float(m[3]),int(m[4])
                    if team not in (2,3):
                        continue
                    record['phase'][team-2]=stage
                    record['frames'][team-2]+=1
                    if stage == 6 and baseline:
                        record['end']='postgame'
                        return
                    if stage!=5:
                        continue
                    ids.add(hero)
                    times[team]=t
                    if len(times)==2 and len(ids)>=10:
                        current=min(times.values())
                        if baseline is None:
                            baseline=now,current,counters(proc.pid)
                            record.update(startup_s=now-start,hero_ids=sorted(ids),startup_disk_read_mib=baseline[2][1]/2**20)
                            previous=now
                        seconds=now-baseline[0]
                        delta=current-baseline[1]
                        if seconds>0 and delta>record.get('game_s',0):
                            record.update(sample_s=seconds,game_s=delta,realtime_x=delta/seconds)
                            previous=now
                            if prime and delta>=2:
                                record['end']='assets primed'
                                return
                            if pilot and seconds>=limit:
                                record['end']='timed sample'
                                return
                if proc.poll() is not None:
                    raise RuntimeError('engine exit %d'%proc.returncode)
                if not baseline and now-start>(480 if lane else 900):
                    raise RuntimeError('clock did not reach ten live bot IDs')
                if baseline and now-previous>30:
                    raise RuntimeError('Lua clocks stopped advancing')
                if now-start>4200:
                    raise RuntimeError('match timeout')
                time.sleep(.05)
        finally:
            sample(proc.pid,record)
            if baseline and record.get('sample_s') and proc.poll() is None:
                end=counters(proc.pid)
                record.update(play_cpu_cores=(end[0]-baseline[2][0])/record['sample_s'],
                              play_disk_read_mib=(end[1]-baseline[2][1])/2**20,
                              play_read_calls_mib=(end[2]-baseline[2][2])/2**20)
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid,signal.SIGTERM)
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
                except ProcessLookupError:
                    pass
            usage=resource.getrusage(resource.RUSAGE_CHILDREN)
            record['engine_cpu_s']=usage.ru_utime+usage.ru_stime
            record['elapsed_s']=CLOCK()-start
            record['engine_peak_rss_mib']=max(record.get('engine_peak_rss_mib',0),usage.ru_maxrss/1024)


def play(game, env, ports, record, log):
    speed = int(os.environ['DRL_SPEED'])
    args = ['/usr/bin/stdbuf', '-oL', '-eL', str(game/BIN/'dota2'), '-dedicated', '-nogc', '-nowatchdog', '-console',
            '-ip', '127.0.0.1', '-port', str(ports[0]), '-threads', str(record['cores']),
            '+sv_lan', '1', '+sv_cheats', '1', '+sv_hibernate_when_empty', '0',
            '+dota_force_gamemode', '1', '+dota_start_ai_game', '1', '+dota_surrender_on_disconnect', '0',
            '+dota_auto_surrender_all_disconnected_timeout', '86400', '+host_timescale', str(speed),
            '-fill_with_bots', '+map', 'dota']
    return play_clock(args,game,env,record,log)


def main():
    cores, rank = int(sys.argv[1]), int(os.environ['SLURM_PROCID'])
    cpus = sorted(os.sched_getaffinity(0))
    # Physical core IDs are disjoint across concurrent steps on these single-thread-per-core nodes.
    first = 18000 + 16 * cpus[0]
    ports = [first]
    slot = Path(os.environ['DRL_TMP'])/('c%d'%cores)/('slot%03d'%rank)
    record = dict(mode=os.environ['DRL_MODE'], rank=rank, cores=cores, affinity=cpus, ports=ports, ok=False)
    log = slot/'console.log'
    try:
        links = [name for index, name in socket.if_nameindex()]
        if links != ['lo'] or Path('/home').exists() or Path('/scratch').exists():
            raise RuntimeError('sandbox isolation failed; refusing to launch')
        record['interfaces'] = links
        record['netns'] = os.readlink('/proc/self/ns/net')
        if len(cpus) != cores:
            raise ValueError('wrong Slurm affinity: {}'.format(cpus))
        game, env = runtime_env(slot)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.bind(('127.0.0.1', ports[0]))
        if record['mode'] == 'check':
            sanity(game, env, ports, record)
        else:
            time.sleep(rank // 8 * 1.0)
            play(game, env, ports, record, log)
            if record.get('game_s', 0) <= 0:
                raise RuntimeError('no measured gameplay')
        record['ok'] = True
    except Exception as e:
        record['error'] = str(e)
        traceback.print_exc()
    finally:
        if log.exists():
            with log.open('rb') as f:
                f.seek(max(0, log.stat().st_size - 65536))
                (slot/'tail.txt').write_bytes(f.read())
        (slot/'result.json').write_text(json.dumps(record, indent=2))
    return 0 if record['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
