"""Run only a single private LAN Shadow Fiend exhibition, with DotaTV recording."""
import argparse, hashlib, inspect, json, gzip, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
N = ROOT / 'outputs/dota-mid-hl08'
sys.path.insert(0, str(N))
import field8 as f, plan8 as plan, pool8 as pool, journal8 as journal
from field8 import lib, hl, sub

def digest(b):
    return hashlib.sha256(b).hexdigest()

def load_policy(name):
    if name in ('a01', 'a02', 'a03'):
        data = (f.b.models / (name + '.json')).read_bytes()
    elif re.fullmatch('ck[0-9]{4}', name):
        k = int(name[2:])
        data = journal.model(k).read_bytes()
        expected = (json.loads(journal.report(k, False).read_bytes())['checkpoint_sha']
                    if k else digest(journal.START.read_bytes()))
        if digest(data) != expected:
            raise SystemExit('Checkpoint digest mismatch: ' + name)
    else:
        raise SystemExit('Choose a01, a02, a03 or an existing ckNNNN checkpoint')
    return json.loads(data), digest(data)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('action', choices=('check', 'play', 'read'), default='check', nargs='?')
parser.add_argument('--radiant', default='a03')
parser.add_argument('--dire', default='a02')
args = parser.parse_args()
names = [args.radiant, args.dire]
w, sums = zip(*(load_policy(n) for n in names))
key = 'sf_' + '_'.join(names)
V = ROOT / 'work/scratch/exhibitions' / key
O = V / 'export'
if args.action == 'play':
    if sys.platform != "darwin" or not __debug__ or not (N/'STOP').is_file():
        raise SystemExit('Enable assertions and explicitly stop the trainer before playing.')
    if not (lib.engine.H/'slot0/game').is_dir():
        raise SystemExit('Prepare a local lab slot first.')
    f.TMP = ROOT
    if f.free() < 6:
        raise SystemExit('At least 6 GiB free space required.')
f.TMP = f.b.TEMP = lib.TEMP = hl.TEMP = V
source=inspect.getsource(lib.engine._play)
actors=f.init()
src,players=plan.version(w[0],actors,w[1])
idx=f.BOTS.index('nevermore')
g=dict(f.game(idx,idx,361042038,0,600,'new0','old1'),match=key)
header,program=lib.common_header(*g['sides'],players,src)
lib.validate(hl.player(),hl.laboratory(),header,program)
# Adapt the isolated local server's DotaTV settings for saving a 30 Hz demo.
source=sub(source,' and rad!=dire','')
source=sub(source,'    console=g/',"""    (g/'dota/replays').mkdir(exist_ok=True)
    args[args.index('-threads')+1]='1'
    idx=args.index('+map')
    args[idx:idx]=['+tv_enable','1','+tv_enable_delta_frames','0','+tv_deltacache','0','+tv_threaded_merge_entity_deltas','0','+tv_window_size','3','+tv_instant_replay_full_frame_build_threaded','0','+tv_dota_auto_record','0','+tv_autorecord','1','+tv_transmitall','1','+tv_snapshotrate','30','+tv_delay','0','+tv_relayvoice','0','+tv_port','28992']
    console=g/""")
source=sub(source,'stdin=sp.DEVNULL','stdin=sp.PIPE')
source=sub(source,'                time.sleep(.4)',"""                time.sleep(.25)
                if _hl8_free()<4 or log.stat().st_size>24*1024**2 or (console.exists() and console.stat().st_size>24*1024**2):
                    break""")
source=sub(source,'                p.terminate()',"""                try:
                    p.stdin.write(b'echo STOP_FILM\\ntv_status\\ntv_stoprecord\\n')
                    p.stdin.flush()
                    time.sleep(1.0)
                    p.stdin.write(b'quit\\n')
                    p.stdin.flush()
                    p.wait(timeout=4)
                except (OSError,ValueError,sp.TimeoutExpired):
                    if p.poll() is None:p.terminate()""")
exec(compile(source,'<solo-record>', 'exec'),lib.engine.__dict__)
print('Frozen exhibition',g,sums,flush=True)
dst=O/(key+'.dem')
if args.action == 'play':
    O.mkdir(parents=True, exist_ok=False)
    assert not dst.exists() and not (V/(key+'.con')).exists()
    with lib.active(1):
        hl.deploy(1,'sf')
        print('Standalone private DotaTV match starting',flush=True)
        rc,wall=lib.engine.play(0,g['seed'],'nevermore','nevermore','hl3','hl3',horizon=600,speed=8,tag=key,limit=255,program=program,header=header)
        print('exit',rc,'seconds',wall,flush=True)
        (V/'wall').write_text(str(wall))
if args.action in ('play', 'read'):
    raw=(V/(key+'.con')).read_bytes()
    print([x for x in raw.decode(errors='ignore').splitlines() if lib.re.search(r'(?i)recording (.*demo|to|.*\.dem)|tv_record|tv_stoprecord|STOP_FILM|\.dem|LANE_END |HL8_CHECK',x)][-14:],flush=True)
    errors=lib.re.findall(lib.arena.badlua,raw)
    assert not errors and raw.count(b'LANE_END ')==2, (len(errors),raw.count(b'LANE_END '))
    lines=(s.split(b'[VScript] ',1)[1] for s in raw.splitlines() if b'[VScript] ' in s)
    stream=b'\n'.join(s for s in lines if s.startswith(lib.arena.keep))+b'\n'
    (V/'events.gz').write_bytes(gzip.compress(stream,mtime=0))
    data=f.score.events(stream)
    details,errors=lib.lanescore(stream,g)
    assert not errors,errors
    record=journal.validate_data(g,stream,float((V/'wall').read_text()),sums[0])
    assert record['samples']==[]
    for i,r in enumerate(record['rows']):
        r.update(checkpoint=names[i],sha256=sums[i],max_error=pool.check_actor(data[i,'V5_CHOICE'],w[i]))
        print(i,r)
    demos=sorted((V/'slot0/game').rglob('*.dem'),key=lambda x:x.stat().st_mtime)
    for path in demos: print(path.relative_to(V),path.stat().st_size)
    p=demos[-1];content=p.read_bytes()
    assert content.startswith(b'PBDEMS2') and len(content)>1000000
    if not dst.exists():dst.write_bytes(content)
    assert dst.read_bytes()==content
    result=dict(case=g,players=record['rows'],demo_sha256=digest(content),events_sha256=digest(stream),server_seconds=record['wall'],training=False)
    (O/(key+'.json')).write_text(json.dumps(result,indent=2))
    (V/'summary.json').write_text(json.dumps(details,indent=2))
    print('Export:', dst)
    print('Verified',len(content),'bytes')
