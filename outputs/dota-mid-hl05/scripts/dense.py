"""Upgrade labels without changing earlier results or the runtime's observations."""
from pathlib import Path
root=Path(__file__).resolve().parent.parent
def change(s,a,b):
    if b in s:return s
    assert s.count(a)==1,a
    return s.replace(a,b)
def enrich(s):
    k="        for t in range(60,limit+1,60):"
    s=change(s,k,"""        # Time-averaged earned cash and XP across four-tick observations.
        # Income retained through a purchase stays in the economic score.
        # For the exact landmarks, prefer the server's independent XP count.
        paid=[(float(x[1]),int(x[4])) for x in d[p,'A_BUILD']
              if int(x[2]) and int(x[4])>0 and int(x[5])-int(x[6])==int(x[4])]
        cash=0;last=0;cum_cash=0;cum_xp=0
        for snap in s:
            while last<len(paid) and paid[last][0]<=snap[1]+.0002:
                cash+=paid[last][1];last+=1
            cum_cash+=int(snap[9]-s[0][9])+cash
            cum_xp+=xp(snap)-xp(s[0])
        score['avg_gold']=round(cum_cash/len(s),4)
        score['avg_xp']=round(cum_xp/len(s),4)
        for t in range(30,limit+1,30):
            a=at(t);j=str(t)
            score['cash_t'+j]=int(a[9]-s[0][9])+sum(b for u,b in paid if u<=a[1]+.0002)
            score['xp_t'+j]=xpByT.get(t,xp(a))-xpByT.get(0,xp(s[0]))
"""+k)
    k="        x['lead']=x['lh']-other['lh']"
    return change(s,k,k+"""
        x['margin_gold']=round(x['avg_gold']-other['avg_gold'],4)
        x['margin_xp']=round(x['avg_xp']-other['avg_xp'],4)""")
def update_grade(s):
    return change(s,"+.0028*row['netxp']+.002*row['netgold']-.022*row['low_pct']", """+.0021*row['netxp']+.00145*row['netgold']-.022*row['low_pct']
            +.0014*row.get('margin_xp',row['netxp']*.5)+.0011*row.get('margin_gold',row['netgold']*.5)""")
def stop(s):
    k='function U:Action_MoveToLocation(p) order(DOTA_UNIT_ORDER_MOVE_TO_POSITION,nil,p) end'
    return change(s,k,k+'\nfunction U:Action_ClearActions(stop) order(DOTA_UNIT_ORDER_STOP) end')
def edit():
    for name,fn in [('score.py',enrich),('evolution.py',update_grade),('dragon.lua',stop)]:
        f=root/name
        src=fn(f.read_text())
        if name.endswith('.py'):compile(src,name,'exec')
        if src!=f.read_text():f.write_text(src)
def test():
    import sys
    sys.path.insert(0,str(root))
    import forensics
    d={};exec(enrich((root/'score.py').read_text()),d)
    num=0
    for group in ['gear','pro5','smoke9']:
        for m,old,trace in forensics.games(group):
            rows,errors=d['score'](trace,m)
            for i,r in enumerate(rows):
                assert all(r[k]==v for k,v in old[i].items())
                assert r['cash_t300']==r['gold'] and r['xp_t300']==r['xp']
                for k in ('gold','xp'):assert rows[1-i]['margin_'+k]==-r['margin_'+k]
                num+=1
    print('verified earlier metrics, 300s endpoints and symmetric margins',num)
if __name__=='__main__':
    import sys
    if sys.argv[1]=='apply':edit()
    if sys.argv[1]=='test':test()
