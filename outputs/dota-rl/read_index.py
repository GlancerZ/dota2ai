"""Record a size-limited list of resident pages in the user's VPK files after a sample."""
import ctypes
import json
import mmap
import os
from pathlib import Path
import re


def resident(path):
    libc = ctypes.CDLL(None, use_errno=True)
    with path.open('rb') as source:
        size = os.fstat(source.fileno()).st_size
        page = mmap.PAGESIZE
        vector = ctypes.create_string_buffer((size + page - 1) // page)
        with mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_COPY) as mapping:
            pointer = ctypes.c_char.from_buffer(mapping)
            rc = libc.mincore(ctypes.byref(pointer), ctypes.c_size_t(size), vector)
            del pointer
            if rc:
                raise OSError(ctypes.get_errno(), 'mincore')
            return [(m.start() * page, min(m.end() * page, size))
                    for m in re.finditer(bytes([1]) + b'+', vector.raw)]


def main():
    root = Path(os.environ['DRL_GAME'])
    out = Path(os.environ['DRL_OUT'])
    if not os.environ.get('SLURM_JOB_ID') or os.environ['DRL_IO'] != 'shared':
        raise SystemExit('Generate a read index only after a shared-storage sample on a compute node.')
    version = (root/'dota/steam.inf').read_text()
    spans = {}
    for part in ('core','dota'):
        for path in sorted((root/part).glob('pak01_[0-9]*.vpk')):
            ranges = resident(path)
            if ranges:
                spans[str(path.relative_to(root))] = ranges
    size = sum(end-start for ranges in spans.values() for start,end in ranges)
    data = json.dumps(dict(version=version, spans=spans))
    (out/'read_index.json').write_text(data)
    print(f'Resident VPK regions in {len(spans)} files, {size/2**20:.1f} MiB')
    if size == 0 or size > 2048*1024**2:
        print('Index outside configured size range. Kept existing prefetch list.')
        return
    base = Path(os.environ['DRL_BASE'])
    tmp = base/('read-index-'+os.environ['SLURM_JOB_ID']+'.tmp')
    tmp.write_text(data)
    tmp.replace(base/'readahead.json')


if __name__ == '__main__':
    main()
