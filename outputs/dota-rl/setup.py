"""Validate the Linux install. Stage common libraries once per node and keep large packs shared."""
import os
import fcntl
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import shutil
import sys
import time
from pathlib import Path

BASE = Path(os.environ['DRL_BASE'])
GAME = Path(os.environ['DRL_GAME'])
SDK = BASE / 'sdk/linux64'
BIN = 'bin/linuxsteamrt64'
NEEDED = [BIN+'/dota2', BIN+'/libengine2.so', 'dota/'+BIN+'/libserver.so',
          'dota/gameinfo.gi', 'core/pak01_dir.vpk', 'dota/pak01_dir.vpk', 'dota/pak01_000.vpk',
          'dota/maps/dota.vpk']


def validate(verbose=False):
    errors = []
    lock = BASE/'installer/install.lock'
    if lock.exists():
        with lock.open('rb') as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                errors.append('installation in progress')
    for name in ('core', 'dota'):
        if not (GAME/name).is_dir():
            continue
        parts = {int(m.group(1)) for f in os.listdir(GAME/name)
                 if (m := re.fullmatch(r'pak01_([0-9]+)\.vpk', f))}
        if parts and len(parts) != max(parts)+1:
            errors.append(f'{name} has gaps in pak01 archives')
        if verbose and parts:
            print(f'{name} has {len(parts)} numbered packs, highest index {max(parts)}')
    for file in [GAME / item for item in NEEDED] + [SDK/'steamclient.so']:
        ok = file.is_file() and file.stat().st_size > 0
        if verbose:
            print('ok' if ok else 'MISSING', file)
        if not ok:
            errors.append(file)
    if not os.access(GAME / BIN / 'dota2', os.X_OK):
        errors.append('dota2 needs execute permission')
    bots = os.getenv('DRL_BOTS')
    if bots and (not Path(bots).is_absolute() or not Path(bots).is_dir()):
        errors.append('DRL_BOTS must be an absolute directory with your bot Lua scripts')
    if errors:
        raise SystemExit('Cannot start Dota 2. Check ~/dota-rl/install.sh or DRL_GAME. Missing: ' +
                         ', '.join(map(str, errors)))
    print('Required Linux game files detected.')


def stage():
    began = time.monotonic()
    dest = Path(os.environ['DRL_TMP'])
    check = os.environ['DRL_MODE'] == 'check'
    stage_all = os.environ['DRL_IO']=='local'
    packs = dest/'packs'
    queue = []
    if stage_all:
        packs.mkdir()
    if not check:
        validate()
    # Hard links inside the work directory share one set of libraries per node.
    # Bulk resources always appear at /packs. Only the backing directory changes.
    def copy(src, dst):
        src = Path(src)
        if ((src.suffix == '.vpk' and not src.name.endswith('_dir.vpk') and src.name != 'dota.vpk')
                or src.suffix in ('.webm', '.mp4', '.mov', '.wav')):
            Path(dst).symlink_to(Path("/packs")/src.relative_to(GAME))
            if stage_all:
                queue.append((src, packs/src.relative_to(GAME)))
        elif src.suffix == '.vpk' or '.so' in src.suffixes:
            queue.append((src, Path(dst)))
        else:
            shutil.copy2(src, dst)
    local = dest / 'template'
    if check:
        for path in (BIN, 'dota/'+BIN):
            shutil.copytree(GAME/path, local/path)
    else:
        # Skip non-runtime content. Keep the Dota map, other map packs use symlinks.
        def ignore(path, names):
            unused = {'tools', 'win64', 'dota_addons', 'dota_lv', 'dota_koreana', 'dota_russian',
                      'dota_schinese', 'backgrounds', 'replays'}
            return [f for f in names if f in unused or f.endswith(('.log', '.dem', '.dmp', '.mdmp'))]
        shutil.copytree(GAME, local, copy_function=copy, ignore=ignore)
        if os.getenv('DRL_BOTS'):
            target = local / 'dota/scripts/vscripts/bots'
            if target.exists():
                shutil.rmtree(target)  # only inside this job's new, private copy
            shutil.copytree(os.environ['DRL_BOTS'], target, ignore=shutil.ignore_patterns('.git'))
        target = local/'dota/scripts/vscripts/bots'
        target.mkdir(parents=True, exist_ok=True)
        meter = target/'ability_item_usage_generic.lua'
        if meter.exists():
            if b'BOTCLOCK' not in meter.read_bytes():
                raise SystemExit('Existing custom bot file requires its own clock.lua hook. No file overwritten.')
        else:
            shutil.copy2(dest/'clock.lua', meter)
    def stage_one(pair):
        source, target = pair
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source, target)
        size = target.stat().st_size
        if size != source.stat().st_size:
            raise IOError(f'Incomplete copy {source.name}')
        if stage_all and size >= 1024**2:
            # Once a local copy exists the scratch copy is never used by a match.
            # Hint that this job no longer needs these clean source pages cached.
            try:
                with source.open('rb') as handle:
                    os.posix_fadvise(handle.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            except (AttributeError, OSError):
                pass
        return size
    required = sum(src.stat().st_size for src, _ in queue)
    if required+2*1024**3 > shutil.disk_usage(dest).free:
        raise SystemExit('Insufficient node-local disk for staging. No game launched.')
    print(f'Staging {len(queue)} files ({required/2**30:.2f} GiB) once, mode={os.environ["DRL_IO"]}')
    copied = 0
    last = time.monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for future in as_completed([pool.submit(stage_one,item) for item in queue]):
            copied += future.result()
            if time.monotonic()-last >= 60:
                print(f'Staged {copied/2**30:.2f}/{required/2**30:.2f} GiB')
                last = time.monotonic()
    shutil.copytree(SDK, dest/'sdk')
    for path in (local/BIN, local/'dota'/BIN, dest/'sdk'):
        for f in path.glob('*.so*'):
            f.chmod(0o700)
    summary = dict(mode=os.environ['DRL_IO'], bytes_in_bulk_copy=copied,
                   staging_s=time.monotonic()-began, files_in_bulk_copy=len(queue))
    (Path(os.environ['DRL_OUT'])/'staging.json').write_text(json.dumps(summary,indent=2))
    print('Node-local staging complete', summary)


def private_game(slot):
    # A real path for the executable keeps Source 2 paths private to the worker.
    def link_or_copy(src, dst):
        if '.so' in Path(src).suffixes or Path(src).suffix == '.vpk' or Path(src).name == 'dota2':
            os.link(src, dst)
        elif 'cfg' in Path(src).parts or Path(src).suffix in ('.cfg', '.vcfg', '.txt', '.gi', '.json'):
            shutil.copy2(src, dst)
        else:
            os.link(src, dst)
    root = Path(os.environ['DRL_TMP'])
    game = slot / 'game'
    shutil.copytree(root/'template', game, symlinks=True, copy_function=link_or_copy)
    (slot/'.steam').mkdir()
    (slot/'.steam/sdk64').symlink_to('/work/sdk', target_is_directory=True)
    (slot/'tmp').mkdir()


def runtime_env(slot):
    game = slot/'game'
    root = Path(os.environ['DRL_TMP'])
    env = os.environ.copy()
    env.update(HOME=str(slot), TMPDIR=str(slot/'tmp'), XDG_CACHE_HOME=str(slot/'.cache'),
               LD_LIBRARY_PATH=':'.join(map(str, [game/BIN, game/'dota'/BIN, root/'sdk'])),
               ENABLE_PATHMATCH='1', SteamAppId='570', SteamGameId='570')
    return game, env


if __name__ == '__main__':
    if sys.argv[1] == 'stage':
        stage()
    elif sys.argv[1] == 'slot':
        private_game(Path(sys.argv[2]))
    else:
        validate(sys.argv[1] == 'status')
