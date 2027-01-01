import sys,time,os,signal,subprocess as sp,shutil,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
C=HERE/'templates'
H=ROOT/'work/scratch/hl5-lab'
from roster import BOTS,ORIGINAL,settings
def _play(slot,seed,rad,dire,a,b,horizon=300,speed=16,tag='probe',limit=110,program=None,header='',sdk=None,dkroute='hero'):
    assert type(slot) is int and 0<=slot<8 and re.fullmatch(r'[a-zA-Z0-9_-]{1,70}',tag)
    assert type(horizon) is int and 60<=horizon<=900 and 1<=speed<=100
    t=H/f'slot{slot}';g=t/'game';ad=g/'dota_addons/midlab'
    lane=C/'lane'
    config=(C/'config00.lua').read_text()
    config=config.replace('85435733',str(seed)).replace('["horizon"]=300','["horizon"]='+str(horizon)).replace('[2]="lane50",[3]="lane50"',f'[2]="{a}",[3]="{b}"')
    assert rad in BOTS and dire in BOTS and rad!=dire
    for name,model in [(rad,a),(dire,b)]:
        assert model=='hl3' or (model in ('lane50','lane40') and name in ORIGINAL)
    config+='\n'+settings()
    draft='local DRAFT={[2]={"'+rad+'"},[3]={"'+dire+'"}}\n'
    def weights(model):
        if model=='hl3':return '{}'
        return (lane/(model+'.lua')).read_text()
    base=(lane/'player.lua').read_text()
    if program is not None or (HERE/'policy.lua').exists():
        from integrate import patch
        base=patch(base,program)
    bot=config+'\n'+header+'\n'+'\nlocal HOME_MODEL='+weights(a)+'\nlocal AWAY_MODEL='+('HOME_MODEL' if a==b else weights(b))+'\n'+base
    from dragon import scripts
    lab=(lane/'lab.lua').read_text()
    # Delay forcing the horn (not the in-game clock). A race can otherwise leave
    # a Valve bot controlling shopping or introduce a 500+ ms order delay.
    assert lab.count('if i==5 then')==1 and lab.count('if i==10 then')==1
    lab=lab.replace('if i==5 then','if i==21 then').replace('if i==10 then','if i==26 then')
    shop='function ItemPurchaseThink() end'
    if sdk is None and 'dragon_knight' in (rad,dire):lab,shop=scripts(config,header,base,lab)
    if sdk is not None:
        assert program is None and dkroute in ('hero','shop','fallback')
        assert sdk.startswith('-- Private mid practice.') and 'function Think()' in sdk
        bot='local HL5_DIAGNOSTIC=true\n'+sdk
        if dkroute=='shop':shop=bot+'\nItemPurchaseThink=Think\nThink=nil\n'
    wants_trace='true' if '["collect"]=true' in header else 'false'
    lab=(HERE/'observer.lua').read_text()+'\n'+lab.replace('function Activate()', 'function Activate() startObserver('+wants_trace+')')
    for p in [ad/'scripts/vscripts/bots',g/'dota/scripts/vscripts/bots']:
        (p/'hero_selection.lua').write_text(draft+(lane/'hero_selection.lua').read_text())
        (p/'bot_generic.lua').write_text(bot)
        hero_script=p/'bot_dragon_knight.lua'
        if sdk is not None and dkroute=='fallback':hero_script.unlink(missing_ok=True)
        else:hero_script.write_text(bot if sdk is not None and dkroute=='hero' else 'function Think() end')
        (p/'item_purchase_dragon_knight.lua').write_text(shop)
        override=p/'item_purchase_generic.lua'
        empty='-- The same delayed shopper is called by Think().\nfunction ItemPurchaseThink() end\n'
        if sdk is not None:
            assert not override.exists() or override.read_text()==empty
            override.write_text(empty)
        elif override.exists() and override.read_text()==empty:
            override.unlink()
    shutil.copyfile(lane/'addoninfo.txt',ad/'addoninfo.txt')
    (ad/'scripts/vscripts/addon_game_mode.lua').write_text(draft+lab)
    binary=g/'bin/osx64/dota2.app/Contents/MacOS/dota2'
    args=[str(binary),'-dedicated','-insecure','-nogc','-nowatchdog','-console','-condebug','-dev','-addon','midlab','-ip','127.0.0.1','-port',str(28721+slot),'-threads','2','+dota_bot_disable','0','+dota_server_wait_for_lobby','0','+dota_wait_for_players_to_load','0','+sv_lan','1','+sv_cheats','1','+sv_hibernate_when_empty','0','+dota_1v1_skip_strategy','1','+dota_surrender_on_disconnect','0','+dota_auto_surrender_all_disconnected_timeout','86400','+host_timescale',str(speed),'+map','dota','gamemode','15','customgamemode','midlab']
    env=dict(PATH='/usr/bin:/bin',HOME=str(t/'home'),TMPDIR=str(t/'home')+'/',USER=os.environ.get('USER','local'),DYLD_LIBRARY_PATH=str(g/'bin/osx64')+':'+str(Path.home()/'Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS'),LANG='en_US.UTF-8')
    console=g/'dota/console.log'
    log=H/(tag+'.log')
    console.unlink(missing_ok=True)
    begin=time.monotonic()
    with log.open('wb') as sink:
        p=sp.Popen(args,env=env,cwd=g,stdin=sp.DEVNULL,stdout=sink,stderr=sp.STDOUT,start_new_session=True)
        try:
            while p.poll() is None and time.monotonic()-begin<limit:
                time.sleep(.4)
                f=console if console.exists() else log
                with f.open('rb') as fp:
                    fp.seek(max(0,f.stat().st_size-60000))
                    data=fp.read()
                if any(m in data for m in (b'Script Runtime Error:',b'MID_REJECT',b'LANE_WRONG_PICK',b'Script Compile Error',b'Error running script')) or data.count(b'LANE_END ')>=2:break
        finally:
            if p.poll() is None:
                p.terminate()
                try:p.wait(timeout=3)
                except sp.TimeoutExpired:p.kill();p.wait()
            elapsed=round(time.monotonic()-begin,2)
    if console.exists():shutil.move(console,H/(tag+'.con'))
    return p.returncode,elapsed

def play(slot,seed,rad,dire,a,b,horizon=300,speed=16,tag='probe',limit=110,program=None,header='',sdk=None,dkroute='hero'):
    """In local lab games, only the regular delayed shopper may buy items.
    Keep the private-room SDK's own callbacks intact. External alternative
    economies can install an identical no-op callback for their own lifetime."""
    assert type(slot) is int and 0<=slot<8 and rad in BOTS and dire in BOTS
    def invoke():
        return _play(slot,seed,rad,dire,a,b,horizon,speed,tag,limit,program,header,sdk,dkroute)
    if sdk is not None:return invoke()
    root=H/f'slot{slot}'
    assert not root.is_symlink() and root.resolve().parent==H.resolve()
    g=root/'game'
    created=[]
    empty='function ItemPurchaseThink() end\n'
    sdk_empty='-- The same delayed shopper is called by Think().\n'+empty
    try:
        for parent in [g/'dota/scripts/vscripts/bots',g/'dota_addons/midlab/scripts/vscripts/bots']:
            assert parent.resolve().is_relative_to(root.resolve())
            for key in ['generic']+[x for x in (rad,dire) if x in ('windrunner','nevermore')]:
                path=parent/('item_purchase_'+key+'.lua')
                assert not path.is_symlink()
                if path.exists():
                    body=path.read_text()
                    if body==empty:continue
                    # Matches the cleanup of prior SDK trials in _play.
                    assert key=='generic' and body==sdk_empty,('Unrecognized purchase callback',path)
                path.write_text(empty)
                created.append(path)
        return invoke()
    finally:
        for path in created:
            assert not path.is_symlink() and path.read_text()==empty
            path.unlink()
