"""Opt-in portable controller trials. No changes to standard match dispatch."""
from pathlib import Path
p=Path(__file__).resolve().parent.parent/'engine.py';s=p.read_text()
def edit(a,b):
    global s
    if b in s:return
    assert s.count(a)==1,a
    s=s.replace(a,b)
edit("limit=110,program=None,header=''):", "limit=110,program=None,header='',sdk=None,dkroute='hero'):")
edit("    if 'dragon_knight' in (rad,dire):lab,shop=scripts(config,header,base,lab)","""    if sdk is None and 'dragon_knight' in (rad,dire):lab,shop=scripts(config,header,base,lab)
    if sdk is not None:
        assert program is None and dkroute in ('hero','shop','fallback')
        assert sdk.startswith('-- Private mid practice.') and 'function Think()' in sdk
        bot='local HL5_DIAGNOSTIC=true\\n'+sdk
        if dkroute=='shop':shop=bot+'\\nItemPurchaseThink=Think\\nThink=nil\\n'""")
edit("""        (p/'bot_dragon_knight.lua').write_text('function Think() end')
        (p/'item_purchase_dragon_knight.lua').write_text(shop)""","""        hero_script=p/'bot_dragon_knight.lua'
        if sdk is not None and dkroute=='fallback':hero_script.unlink(missing_ok=True)
        else:hero_script.write_text(bot if sdk is not None and dkroute=='hero' else 'function Think() end')
        (p/'item_purchase_dragon_knight.lua').write_text(shop)
        override=p/'item_purchase_generic.lua'
        empty='-- The same delayed shopper is called by Think().\\nfunction ItemPurchaseThink() end\\n'
        if sdk is not None:
            assert not override.exists() or override.read_text()==empty
            override.write_text(empty)
        elif override.exists() and override.read_text()==empty:
            override.unlink()""")
p.write_text(s)
