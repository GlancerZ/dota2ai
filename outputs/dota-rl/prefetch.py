"""Use a bounded, per-build read-ahead index. Reads only immutable VPK regions."""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import time


def warm(pair):
    rel, spans = pair
    if not re.fullmatch(r'(core|dota)/pak01_[0-9]+[.]vpk', rel):
        return 0
    total = 0
    with open(Path(os.environ['DRL_GAME'])/rel,'rb',buffering=0) as f:
        size = os.fstat(f.fileno()).st_size
        for a,b in spans:
            if not 0 <= a < b <= size:
                continue
            f.seek(a)
            while a < b:
                chunk = f.read(min(1024**2,b-a))
                if not chunk:
                    break
                total += len(chunk)
                a += len(chunk)
    return total


if __name__ == '__main__':
    path = Path(os.environ['DRL_BASE'])/'readahead.json'
    if os.environ['DRL_MODE']=='lane' and path.with_name('lane-readahead.json').is_file():
        path=path.with_name('lane-readahead.json')
    if path.is_file() and os.environ['DRL_MODE'] != 'check':
        data = json.loads(path.read_text())
        if data['version'] == (Path(os.environ['DRL_GAME'])/'dota/steam.inf').read_text():
            spans = data['spans']
            t = time.monotonic()
            if sum(b-a for items in spans.values() for a,b in items) <= 2048*1024**2:
                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                    size = sum(pool.map(warm,spans.items()))
                print('Prefetched %.1f MiB in %.1fs' % (size/1048576,time.monotonic()-t))
