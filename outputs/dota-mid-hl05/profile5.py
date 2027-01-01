"""Compare actors and identify the time/health/attack factors they can improve."""
import statistics as st,sys,collections as co
from arena import readout,BOTS,BASE,HERE,write_csv,sha
from score import read
def rows(*labels):
    return [dict(x,label=l) for l in labels for x in readout(l,False)]
def metrics(a,fields):
    return [round(st.mean(s[k] for s in a),2) for k in fields.split()]
def table(a,group='hero',fields='lh deny opp_lh netxp deaths health trades spells cs_spells hurt1 hurt2 hurt3'):
    if not a:return
    print(group,'n',fields)
    for n in ['*',*sorted(set(r[group] for r in a))]:
        sel=[r for r in a if n=='*' or r[group]==n]
        print(n,len(sel),*metrics(sel,fields))
def events(a):
    src=None
    for row in a:
        f=BASE/row['label']/(row['match']+'.gz')
        if src!=f:d=read(f);src=f
        yield row,d
def health_summary(a):
    # Position and distance to mid, sampled every 32 ticks. Only after first contact.
    from math import hypot
    for r,d in events(a):
        p=r['seat'];back=0;far=0;returns=0;station=True
        for q in d[p,'CS_L']:
            if int(q[0])<220:continue
            x,y=map(float,q[5:7]);z=(1 if p==0 else -1)*(x+y)*-.7071
            if z>3000:
                if station:returns+=1
                station=False;back+=32/30
            if z<1800:station=True
            if int(q[2])==0:far+=32/30
        z=co.Counter(e[1] for e in d[p,'V5_ITEM'])
        yield dict(r,back=back,far=far,rt=returns,fire=z['item_faerie_fire'],tree=z['item_tango'],med=z['item_flask'])
def inventory(label):
    a=rows(label)
    for k in sorted(set(r['policy'] for r in a)):
        u=[r for r in a if r['policy']==k]
        print(label,k,co.Counter(s['build'] for s in u))
    table(list(health_summary(a)),'policy','lh deny netgold netxp deaths health back rt fire med tree')
if __name__=='__main__':
    args=sys.argv[1:]
    if args[0]=='shop':
        for name in args[1:]:inventory(name)
    elif args[0]=='back':
        a=list(health_summary(rows(*args[1:])))
        for policy in sorted(set(s['policy'] for s in a)):
            print(policy)
            table([s for s in a if s['policy']==policy],'hero','lh deny opp_lh deaths health hurt1 hurt2 hurt3 back rt far')
    else:
        a=rows(*args)
        for policy in sorted(set(s['policy'] for s in a)):
            print(policy);table([s for s in a if s['policy']==policy])
