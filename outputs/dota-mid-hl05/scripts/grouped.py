"""Lua 5.1 limits each closure to 60 upvalues. Pack only explicitly listed
per-seat transient scalars into one private table. Reject nested redeclarations."""
import re
DECLS=['drawAt,drawPos,drawDone,drawPeak,drawCount=-99,nil,false,0,0',
       'lastBudget,lastBalance,refill=-99,nil,1.65',
       'tradeFoe,tradeStart,tradeLatest=nil,0,-100',
       'seenFoe,seenSince,lastContact=nil,nil,nil',
       'startOrder,nextStart,blinked=-1,-1,false',
       'evasionAt,channelAt,channelLast=-99,-1,-99',
       'sawRank,phaseLatest,phaseFirst=nil,-100,-100']
def apply(s):
    assert 'hxTransient' not in s
    keys=[];init=[]
    for declaration in DECLS:
        full='local '+declaration+'\n'
        if full not in s:continue
        assert s.count(full)==1
        s=s.replace(full,'')
        names,values=declaration.split('=')
        for name,value in zip(names.split(','),values.split(','),strict=True):
            assert name not in keys and 'cfg.'+name not in s
            keys.append(name)
            if value!='nil':init.append(name+'='+value)
    if not keys:return s
    expr=re.compile(r'\b('+'|'.join(keys)+r')\b')
    for line in s.splitlines():
        q=line.split('--')[0]
        if not expr.search(q):continue
        assert not re.search(r'\.('+ '|'.join(keys) +r')\b',q)
        if 'local ' in q:assert not expr.search(q.split('local ')[-1].split('=')[0])
        for text in re.findall(r"""'[^']*'|"[^"]*\"""",q):
            assert not expr.search(text)
    s=expr.sub(lambda m:'hxTransient.'+m.group(0),s)
    return 'local hxTransient={'+','.join(init)+'}\n'+s
