"""Background trainer for the current user session only."""
import os,sys,time,json,signal,subprocess,contextlib,fcntl,threading,queue,traceback,shutil
os.umask(0o077)
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
from field8 import init,clear,BOTS
from journal8 import *
from plan8 import version,check,N,EVAL,BATCH
import pool8
PAUSE=ROOT/'PAUSE'
STOP=ROOT/'STOP'
WAIT_LOW=5.5
REOPEN=6.25
stop=threading.Event()
guard=threading.RLock()
state=dict(pid=os.getpid(),started=stamp(),rounds=0,tests=0,workers=N,errors=0,phase='启动中',accepted=0,game_type='训练',current=0)
def stopping():return stop.is_set() or STOP.exists()
def show(**changes):
    with guard:
        state.update(changes)
        k=state['rounds'];test=state['game_type']=='评估'
        completed=k*BATCH+(state['accepted'] if not test else 0)
        evaluated=state['tests']*60+(state['accepted'] if test else 0)
        remaining=round(free(),3)
        state.update(updated=stamp(),trained_games=k*BATCH,completed=completed,evaluated=evaluated,free_GiB=remaining)
        atomic(ROOT/'status.json',encode(state),False)
        detail=''
        if k:
            last=json.loads(report(k,False).read_bytes())
            scores=last['train']['overall']
            detail=f"\n最近一轮当前模型的平均成绩，5 分钟正反补 {scores['lh5']:.2f} / {scores['dn5']:.2f}，10 分钟 {scores['verified_lh']:.2f} / {scores['deny']:.2f}。自博弈均值不能单独证明进步。\n"
            if 'history_only' in last:
                metrics=last['history_only']['overall']
                detail+=f"\n上轮对历史版本的 20 局平均金钱差 {metrics['netgold']:+.1f}，经验差 {metrics['netxp']:+.1f}。\n"
        if state.get('history_games'):
            names='、'.join(f'{n} × {qty}' for n,qty in state['opponent_plan'].items())
            detail+=f"\n本轮同版本自博弈 60 局，历史对手 20 局，已完成历史对局 {state['history_done']} 局。对手安排为 {names}。仅当前模型的动作参与更新。\n"
        if (ROOT/'best.json').exists():
            top=json.loads((ROOT/'best.json').read_bytes())
            detail+=f"\n固定对手评估的最高综合分来自第 {top['round']} 轮。详见 [评估记录](evaluation.csv)。\n"
        if state.get('issue'):detail+='\n最近一次异常 '+state['issue'][:160].replace('\n',' ')+'\n'
        md=f"""# 六英雄中路自博弈

**{state['phase']}**　{state['updated']}　进程 {state['pid']}

| 进度 | 数量 |
| --- | ---: |
| 有效自博弈 | {completed:,} / 30,000 |
| 已完成整批训练 | {k*80:,} 局，共 {k} / 375 轮 |
| 与起始模型对照 | {evaluated:,} / 2,400 |
| 当前批次 | {state['game_type']} {state['accepted']} / {60 if test else 80} |
| 剩余磁盘 | {remaining:.2f} GiB |
| 本次进程重试 | {state['errors']} |

[最新完整权重](checkpoints/ck{k:04}.json) · [训练说明和操作方法](README.md)
{detail}
每局 10 分钟，最多 {N} 局并行。每局落盘一次，整轮保存权重和成绩后删除当轮样本。低于 {WAIT_LOW} GiB 暂停开局，恢复到 {REOPEN} GiB 后继续。任务运行时定期刷新，休眠或关机时显示最后一次记录。
"""
        atomic(ROOT/'进度.md',md,False)
def protection():
    if PAUSE.exists():return '暂停中，正在结束在途对局'
    if free()<WAIT_LOW:return '磁盘空间不足，暂停开局'
    return ''
@contextlib.contextmanager
def awake():
    # Power-adapter-only sleep assertion. No display assertion.
    p=subprocess.Popen(['/usr/bin/caffeinate','-s','-w',str(os.getpid())],stdin=subprocess.DEVNULL)
    try:yield
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.wait(timeout=3)
            except subprocess.TimeoutExpired:p.kill();p.wait()
def wait_safe():
    reason=protection()
    while reason and not stopping():
        show(phase=('已暂停' if PAUSE.exists() else '磁盘空间不足，已暂停'))
        for _ in range(10):
            if stopping():return
            time.sleep(1)
            if not PAUSE.exists() and free()>=REOPEN:break
        reason=PAUSE.exists() or free()<REOPEN
def identify(actors):
    weights=json.loads(model(0).read_bytes())
    src,_=version(weights,actors)
    version(weights,actors,weights)
    sources=[ROOT/s for s in ('reward8.py','plan8.py','optim8.py','field8.py','journal8.py')]+[SEVEN/s for s in ('network.py','base7.py','standard7.py','quota7.lua','options.lua')]+[lib.OLD/s for s in ('score.py','dragon.lua','engine.py')]
    setup=dict(check(),heroes=list(BOTS),input=sha(model(0).read_bytes()),engine=7031,batch=BATCH,eval_rounds=sorted(EVAL),
        actors=sha(encode(actors)),policy=sha(src.encode()),shop=sha(hl.player().encode()),lab=sha(hl.laboratory().encode()),observer=sha(hl.observer().encode()),
        files={str(path.relative_to(ROOT.parent)):sha(path.read_bytes()) for path in sources})
    once(ROOT/'run.json',encode(setup))

def collect(k,test,chunk,actors):
    parent=model(k if test else k-1)
    versions=pool8.presentation(k,test,chunk,actors)
    historical=sum("opponent" in g for g in chunk)
    history_done=0
    identity=sha(parent.read_bytes())
    todo=queue.Queue()
    for case in pool8.order(chunk):
        path=pending(case)
        if path.exists():
            try:
                pool8.check_record(case,identity)
                history_done+=int("opponent" in case)
                continue
            except (OSError,EOFError,json.JSONDecodeError):
                path.unlink()
        todo.put(case)
    kind='评估' if test else '训练'
    accepted=len(chunk)-todo.qsize()
    phase='与固定对手评估中' if test else '自博弈采集中'
    show(phase=phase,game_type=kind,current=k,accepted=accepted,history_games=historical,history_done=history_done,
         opponent_plan=dict(collections.Counter(g['opponent'] for g in chunk if 'opponent' in g)))
    if todo.empty():return True
    discard=threading.Event()
    def worker(j):
        while not stopping() and not discard.is_set() and not protection():
            try:g=todo.get_nowait()
            except queue.Empty:return
            tag=g['match']
            src,players=versions[g.get('opponent')]
            for trial in range(6):
                if stopping() or discard.is_set() or protection():return
                clear(tag,j)
                try:
                    raw,wall=lib.play(j,g,players,src,tag)
                    r=pool8.validate_data(g,raw,wall,identity)
                    save_record(r)
                except Exception as ex:
                    descr=f'{tag} {type(ex).__name__} {str(ex)[:200]}'
                    with guard:
                        show(errors=state['errors']+1,issue=descr)
                        atomic(TMP/f'failure{j}.txt',traceback.format_exc()[-3200:],False)
                    if protection() or stopping():return
                    if trial==5:
                        discard.set()
                        raise RuntimeError('Six rejected attempts on '+tag) from ex
                    time.sleep(1+trial)
                else:
                    with guard:
                        show(accepted=state['accepted']+1,history_done=state['history_done']+int('opponent' in g),
                            last=dict(match=tag,wall=wall,choices=r['count'],late=r['late'],opponent=g.get('opponent','ck0000' if test else 'self'),
                            scores=[(v['hero'],v['lh5'],v['dn5'],v['verified_lh'],v['deny']) for v in r['rows']]))
                    break
                finally:clear(tag,j)
    with lib.ThreadPoolExecutor(N) as pool:
        jobs=[pool.submit(worker,j) for j in range(N)]
        beat=time.monotonic()
        while not all(j.done() for j in jobs):
            if stop.wait(2):break
            reason=protection()
            if reason or time.monotonic()-beat>18:
                beat=time.monotonic()
                show(phase=reason or phase)
        for j in jobs:j.result()
    return state['accepted']==len(chunk)
def run():
    init_dirs()
    actors=init()
    identify(actors)
    pool8.setup()
    last,tests=recover()
    state.update(rounds=last,tests=tests)
    print(stamp(),'resume after',last,'evaluations',tests,flush=True)
    # Hold the lab lock until we have stopped all slot workers.
    wait_safe()
    if stopping():return
    with lib.active(N):
        hl.deploy(N,'hl08')
        # Recovery after interruptions can leave one uncommitted log pair per slot.
        for pat in ('tr','ev'):
            for ext in ('con','log'):
                for file in TMP.glob(pat+'[0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9].'+ext):file.unlink()
        for k in range(max(1,last),ROUNDS+1):
            for test in ([False,True] if k in EVAL else [False]):
                if report(k,test).exists():continue
                chunk=pool8.cases(k,test)
                while True:
                    wait_safe()
                    if stopping():return
                    with awake():
                        if not collect(k,test,chunk,actors):continue
                        if stopping():return
                        if protection():continue
                        show(phase='汇总对照' if test else '更新 PPO 权重')
                        info=pool8.commit(k,test,chunk,actors)
                    if test:
                        link_scores()
                        show(phase='对照已保存',tests=state['tests']+1,accepted=0)
                    else:
                        show(phase='检查点已保存',rounds=k,accepted=0,history_games=0,history_done=0,opponent_plan={})
                    print(stamp(),'eval' if test else 'train',k,info['decisions'],info['late'],info['checkpoint_sha'][:12],round(free(),2),flush=True)
                    break
    return True
def main():
    TMP.mkdir(exist_ok=True,parents=True)
    signal.signal(signal.SIGTERM,lambda *_:stop.set())
    signal.signal(signal.SIGINT,lambda *_:stop.set())
    with (TMP/'trainer.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            print('Trainer already running',flush=True)
            return
        try:
            finished=run()
            show(phase='全部完成' if finished else '已停止，进度已保留')
        except BaseException as ex:
            show(phase='异常停止，保留断点',issue=type(ex).__name__+' '+str(ex)[:200])
            raise
if __name__=='__main__':main()
