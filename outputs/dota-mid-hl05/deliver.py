"""Package only the side-by-side tested source. The output omits all live game data,
temporary installations, account information, observers and training-only scripts."""
from hostpack import *
import csv,zipfile,hashlib
from pathlib import Path
def verify(tag,a,folder):
    src,shop,bridge=build(a,json.loads((folder/'spec.json').read_text())['seconds'])
    scripts=folder/'scripts/vscripts'
    trial=HERE/'interfaces'/tag
    plan=json.loads((trial/'plan.json').read_text())
    assert src==(scripts/'bots/bot_generic.lua').read_text()==(trial/'bot_generic.lua').read_text()
    assert bridge==(scripts/'mid_practice_dragon.lua').read_text()==(trial/'driver.lua').read_text()
    assert sha(src.encode())==plan['source_hash']
    assert shop==(scripts/'bots/item_purchase_dragon_knight.lua').read_text() and set(plan['routes'])=={'shop'}
    assert shop==src+'\nItemPurchaseThink=Think\nThink=nil\n'
    data=list(csv.DictReader(open(trial/'summary.csv')))
    assert len(data)==16 and set(r['hero'] for r in data)==set(BOTS)
    assert all(not r['issues'] and r['script_errors']=='0' and int(r['orders'])>=2 and int(r['lh'])>=0 for r in data)
    dk=[r for r in data if r['hero']=='dragon_knight']
    assert set(r['seat'] for r in dk)=={'0','1'}
    rows=[]
    for i in range(len(plan['pairs'])):
        record=json.loads((trial/(tag+'_'+str(i)+'.json')).read_text())
        assert not record['errors']
        for r in record['rows']:
            assert r['min_delay']>=266.5 and r['issued']>=2 and r['synced']>=.9*r['issued']
            rows.append({k:r[k] for k in ('seat','hero','opponent','duration','initial_gold','lh','deny','deaths','min_delay','issued','synced')})
    assert len(rows)==len(data)
    for f in list(folder.rglob('*.lua')):
        vm=LuaRuntime()
        s=f.read_text()
        vm.compile(s)
        assert all(needle not in s for needle in ('OB_FRAME','OB_END','OB_DAMAGE','/Users/','os.execute','io.open','newHybrid'))
    return rows
def build_archive(profile,tag,zipname,store=None):
    assert re.fullmatch('[a-zA-Z0-9_.-]{2,55}',zipname)
    a=retrieve(profile)
    trial=HERE/'interfaces'/tag
    seconds=json.loads((trial/'plan.json').read_text())['seconds']
    store=Path(store) if store else HERE/'exports'
    folder=store/zipname
    spec=package(a,folder,seconds=seconds)
    variants=folder/'drafts';variants.mkdir(exist_ok=True)
    for hero in BOTS:freeze(variants/(hero+'.lua'),draft(hero))
    doc=(HERE/'practice_guide.md').read_text()
    guide=doc[doc.index('~~~lua')+6:doc.index('~~~\n',doc.index('~~~lua')+6)]
    LuaRuntime().compile(guide)
    freeze(folder/'README.md',doc)
    rows=verify(tag,a,folder)
    import io
    f=io.StringIO(newline='');writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    freeze(folder/'verification.csv',f.getvalue())
    body=f"""# 独立接口验证

采用 {profile} 配置，实测每局 {seconds} 个游戏秒。8 局包括全部 6 个英雄，龙骑士分别位于天辉和夜魇。16 个席位都有被游戏接受的攻击小兵命令。这里验证实际执行，主要五分钟评估见完整研究报告。

- 决策程序摘要为 \`{spec['controller']}\`。
- 测试中最短战斗指令延迟为 {min(r['min_delay'] for r in rows):.3f} 毫秒。
- 发出 {sum(r['issued'] for r in rows)} 次对兵攻击指令，服务器在同一游戏刻匹配 {sum(r['synced'] for r in rows)} 次。
- 表格逐席位列出正补、反补、死亡和延迟，记录为 [verification.csv](verification.csv)。
- 选人由测试程序固定，诊断模式用本地日志计时。测试时实际载入的控制逻辑和房主模块已逐字核对。未对局外界面和真人接入过程做测试。
"""
    freeze(folder/'CHECK.md',body)
    files=sorted(f for f in folder.rglob('*') if f.is_file() and f.name!='SHA256SUMS')
    assert all(f.suffix in ('.json','.lua','.csv','.md') and not f.is_symlink() for f in files)
    checks={str(f.relative_to(folder)):sha(f.read_bytes()) for f in files}
    freeze(folder/'SHA256SUMS',''.join(v+'  '+k+'\n' for k,v in checks.items()))
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for f in files+[folder/'SHA256SUMS']:
            info=zipfile.ZipInfo(zipname+'/'+str(f.relative_to(folder)),date_time=(2026,12,30,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,f.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    path=store/(zipname+'.zip')
    if path.exists():assert path.read_bytes()==buf.getvalue()
    else:path.write_bytes(buf.getvalue())
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for k,v in checks.items():assert sha(z.read(zipname+'/'+k))==v
    print(zipname,len(files)+1,path.stat().st_size,sha(path.read_bytes()))
    return path
if __name__=='__main__':
    if sys.argv[1]=='test':
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=H) as p:build_archive('protect','sdk3','practice-check',p)
    else:build_archive(*sys.argv[1:])
