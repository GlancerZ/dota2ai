"""Warm selected VPK intervals and retain read-only mappings during rollout."""
import concurrent.futures
import json
import mmap
import os
from pathlib import Path
import re
import time
import zlib


def map_one(pair):
    root=Path(os.environ['DRL_GAME'])
    name,ranges=pair
    if not re.fullmatch(r'(core|dota)/pak01_[0-9]+[.]vpk',name):
        raise ValueError(name)
    with (root/name).open('rb',buffering=0) as file:
        area=mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ)
        total=0
        for a,b in ranges:
            if not 0<=a<b<=len(area):
                raise ValueError('Invalid asset interval')
            # Bulk reads first, then touch mapped pages without retaining a duplicate buffer.
            file.seek(a)
            remaining=b-a
            while remaining:
                block=file.read(min(remaining,1024*1024))
                if not block: raise IOError('Unexpected EOF')
                remaining-=len(block)
            zlib.crc32(memoryview(area)[a:b])
            total+=b-a
    return area,total


def hold_assets():
    if not os.environ.get('SLURM_JOB_ID') or os.environ['DRL_IO']!='shared':
        raise SystemExit('Only available for shared mode inside an allocation')
    start=time.monotonic()
    base=Path(os.environ['DRL_BASE'])
    path=base/'lane-readahead.json'
    if not path.is_file(): path=base/'readahead.json'
    if not path.is_file(): return []
    data=json.loads(path.read_text())
    if data['version']!=(Path(os.environ['DRL_GAME'])/'dota/steam.inf').read_text(): return []
    count=sum(b-a for spans in data['spans'].values() for a,b in spans)
    if not 0<count<=2*1024**3: raise ValueError('Oversized index')
    held=[]
    n=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for f in concurrent.futures.as_completed([pool.submit(map_one,item) for item in data['spans'].items()]):
            m,size=f.result()
            held.append(m)
            n+=size
            if len(held)%50==0: print('Mapped',len(held),'files',round(n/2**20,1),'MiB',flush=True)
    print('Read-only mappings ready',len(held),round(n/2**20,1),'MiB',round(time.monotonic()-start,1),'s',flush=True)
    return held
