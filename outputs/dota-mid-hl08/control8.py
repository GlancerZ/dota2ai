"""Mac session control. No login item or scheduled restart."""
from pathlib import Path
import os,sys,subprocess,plistlib,fcntl,time,hashlib
os.umask(0o077)
N=Path(__file__).resolve().parent
W=N.parents[1]/'work/scratch'
J=W/'hl8'
P=Path(sys.executable)
uid=os.getuid()
domain='gui/'+str(uid)
# Distinct job labels prevent one checkout resuming another checkout's job.
label='local.dota.mid.hl08.train.'+hashlib.sha256(os.fsencode(N)).hexdigest()[:12]
job=domain+'/'+label
def call(*cmd):
    return subprocess.run(['/bin/launchctl',*cmd],capture_output=True,text=True)
def running():
    with (J/'trainer.lock').open('a') as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return True
        return False
def main(action):
    J.mkdir(parents=True,exist_ok=True)
    if action=='status':
        print('训练进程运行中' if running() else '训练进程当前未运行')
        if (N/'进度.md').exists():print((N/'进度.md').read_text())
        return
    if action in ('pause','stop'):
        (N/action.upper()).touch()
        print('已请求'+('暂停' if action=='pause' else '停止')+'，在途对局会先结算，进度将保留。')
        return
    if action not in ('start','resume'):raise SystemExit('status, pause, resume, stop')
    if sys.platform != 'darwin' or not __debug__:
        raise SystemExit('Use macOS with Python assertions enabled.')
    from plan8 import N as slots
    lab = W/'hl5-lab'
    if not all((lab/f'slot{i}/game/dota/steam.inf').is_file() for i in range(slots)):
        raise SystemExit('Prepare game slots first with outputs/dota-mid-hl05/stage.py')
    for name in ['PAUSE','STOP']:(N/name).unlink(missing_ok=True)
    if running():
        print('训练进程已存在，已解除手动暂停。')
        return
    if call('print',job).returncode==0:
        result=call('kickstart',job)
    else:
        spec=dict(Label=label,RunAtLoad=True,KeepAlive=False,WorkingDirectory=str(N),
            ProgramArguments=[str(P),'-B','-u',str(N/'train8.py')],
            StandardOutPath=str(J/'train.out'),StandardErrorPath=str(J/'train.err'),
            ProcessType='Standard',ExitTimeOut=120,EnvironmentVariables={'PYTHONDONTWRITEBYTECODE':'1'})
        plist=N/(label+'.plist')
        plist.write_bytes(plistlib.dumps(spec))
        result=call('bootstrap',domain,str(plist))
    if result.returncode:raise SystemExit((result.stderr or result.stdout)[:360])
    for i in range(20):
        if running():
            print('训练进程已启动，当前登录会话有效。')
            return
        time.sleep(.4)
    print('启动请求已提交，请查看进度或启动日志。')
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'status')
