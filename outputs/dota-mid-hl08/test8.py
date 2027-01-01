"""Temporary sandbox for restart and transaction tests. Never use probe games for the real job."""
import tempfile
from pathlib import Path
import journal8 as j,train8 as t
from field8 import init,game,gzip,sha,TMP,ROOT
from plan8 import check
def main():
    print(check())
    actors=init()
    with tempfile.TemporaryDirectory(dir=TMP,prefix='drycheck_') as path:
        j.ROOT=t.ROOT=Path(path)
        j.MODELS=j.ROOT/'models';j.HIST=j.ROOT/'hist';j.CACHE=j.ROOT/'cache'
        j.init_dirs()
        before=sha(j.model(0).read_bytes())
        assert j.recover()==(0,0)
        chunk=[dict(game(i,i,251000000+i,i),match=f'tr0001-{i:04}') for i in range(6)]
        # Exercise transaction code with an explicitly smaller test batch in a temporary directory.
        j.cases=lambda k,e:chunk
        loaded=[]
        for i,g in enumerate(chunk):
            raw=gzip.decompress((TMP/f'probe8_{i}.gz').read_bytes())
            rec=j.validate_data(g,raw,71,before)
            j.save_record(rec)
            if i==2:
                assert j.recover()==(0,0)
                loaded=[q for q in chunk if j.pending(q).exists()]
                assert len(loaded)==3
                for q in loaded:assert j.check_record(q,before)['count']>0
                try:j.check_record(loaded[0],'mismatch')
                except AssertionError:pass
                else:raise ValueError('accepted stale sample')
                print('partial restart',len(loaded),'out of',len(chunk))
        assert all(j.pending(g).exists() for g in chunk)
        original=j.drop
        j.drop=lambda *a:None
        info=j.commit(1,False,chunk,actors)
        assert info['late']>0 and info['ppo']['epochs'] and sha(j.model(1).read_bytes())!=before
        assert len(list(j.CACHE.glob('*.gz')))==6
        assert all('samples' not in r for r in j.unpack(j.archive(1,False)))
        # Recover the instant between the commit marker and sample cleanup.
        original(1,False);original(1,False)
        assert len(list(j.CACHE.iterdir()))==0
        print('decisions / second half / steps / max error',info['decisions'],info['late'],info['ppo']['steps'],info['ppo']['max_error'])
        print('commit and cleanup recovery OK',sha(j.model(0).read_bytes())==before)
        assert j.model(1).is_file() and j.report(1,False).is_file()
        t.free=lambda:4.9
        assert t.protection()
        t.free=lambda:8.
        assert not t.protection()
        print('space threshold OK')
if __name__=='__main__':main()
