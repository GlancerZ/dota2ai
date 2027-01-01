"""Check forecast calibration, repeated orders, ability cost and teleport completion."""
from forensics import games,records
from score import *
from profile5 import rows,events as playerlogs,table,BASE
import sys,math
def calibration(label):
    forecast=co.defaultdict(list)
    for m,pr,d in games(label):
        q={(p,int(x[0]),int(x[2])):list(map(float,x[3:])) for p in (0,1) for x in d[p,'V5_PICK']}
        if not q:continue
        for r in records(m,pr,d):
            key=r['p'],r['step'],r['uid']
            if key not in q:continue
            z,g,hit,e,h1,take,wait=q[key][:7]
            for field,val in [('gone',g),('hit',hit),('early',e)]:
                b=min(4,int(val*5))
                forecast[r['kind'],field,b].append(dict(hero=r['hero'],pred=val,event=r['result']))
    out=[]
    for (k,field,b),a in sorted(forecast.items()):
        c=co.Counter(x['event'] for x in a)
        out.append(dict(kind=k,field=field,bin=b/5,n=len(a),prediction=round(st.mean(s['pred'] for s in a),4),
             confirmed=c['success'],early=c['early'],late=c['late'],opponent=c['opponent'],veto=c['veto'],
             duplicate=c['duplicate'],other=len(a)-sum(c[j] for j in ['early','late','opponent','veto','duplicate','success'])))
    if out:write_csv(BASE/label/'calibration.csv',out)
    return out
def action_summary(items):
    out=[];spells=co.defaultdict(co.Counter)
    for r,d in playerlogs(items):
        p=r['seat'];player=r['policy']
        use=d[p,'OB_CAST'];skills=d[p,'OB_SPELL']
        total=co.Counter(x[1] for x in use)
        for name in total:
            spells[player,name]['casts']+=total[name]
        for x in skills:
            t,uid,actor,h,power,key=x
            spells[player,key]['hits' if int(actor)>=0 else 'creeps']+=1
            spells[player,key]['hero_damage' if int(actor)>=0 else 'creep_damage']+=float(power)
            if int(actor)<0 and float(power)+.01>=int(h):spells[player,key]['lethal']+=1
        moved=0;ch=d[p,'CS_L'];missed=co.Counter()
        for x in d[p,'V5_RETURN']:
            target=int(x[0]);a=[s for s in ch if target+18<int(s[0])<=target+48]
            if a and min(math.hypot(float(s[5]),float(s[6])) for s in a)<4100:moved+=1
        for x in d[p,'V5_NORETURN']:
            missed['noTower']+=int(x[1]=='0');missed['noScroll']+=int(x[2]=='0');missed['cooldown']+=int(x[3]=='0')
        zones=d[p,'V5_ZONE']
        activations=d[p,'V5_MAGIC']
        out.append(dict(**r,cast=sum(total.values()),tp=total['item_tpscroll'],tp_req=len(d[p,'V5_RETURN']),tp_ok=moved,
            tp_noview=missed['noTower'],tp_empty=missed['noScroll'],tp_cd=missed['cooldown'],
            hero_spell_dmg=sum(float(x[4]) for x in skills if int(x[2])>=0),
            skill_req=len(activations),predicted=sum(int(x[3]) for x in activations),
            spell_hits=sum(int(x[2])<0 for x in skills),spell_target=sum(int(x[2])>=0 for x in skills),
            aggro_sec=round(sum(int(x[1])>0 for x in zones)*32/30,1),tower_sec=round(sum(int(x[5])>0 for x in zones)*32/30,1),
            recovery_sec=round(sum(int(x[8])>0 for x in zones)*32/30,1)))
    return out,[dict(policy=p,name=k,**{f:round(c[f],2) for f in ['casts','hits','hero_damage','creeps','creep_damage','lethal']}) for (p,k),c in sorted(spells.items())]
def report(label):
    a,b=action_summary(rows(label))
    if not a:return
    if b:write_csv(BASE/label/'skills.csv',b)
    write_csv(BASE/label/'action_details.csv',a)
    table(a,'policy','lh deny xp deaths tp_req tp_ok skill_req predicted cs_spells hero_spell_dmg aggro_sec recovery_sec')
if __name__=='__main__':
    for label in sys.argv[1:]:
        report(label)
        for x in calibration(label):
            if x['kind']==5 and x['field']=='gone' and x['bin'] in [0,.8]:print(x)
