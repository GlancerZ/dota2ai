"""Link prospective spell requests to actual casts and damage rather than counting intentions."""
from profile5 import *
from score import teamclock,write_csv
TECH=dict(arrow='windrunner_powershot',orb='puck_illusory_orb',rift='puck_waning_rift',pulse='void_spirit_resonant_pulse',breathe='dragon_knight_breathe_fire',fist='ember_spirit_sleight_of_fist',**{'raze'+str(i):'nevermore_shadowraze'+str(i) for i in range(1,4)})
def link(row,d):
    p=row['seat'];start=teamclock(d,p);used=set()
    for x in d[p,'V5_MAGIC']:
        step,key,value,expected,other,hero,X,Y,mana=x[:9]
        t=int(step)/7.5+start
        name=TECH.get(key,key)
        cast=next((float(w[0]) for w in d[p,'OB_CAST'] if w[1]==name and t+.24<=float(w[0])<=t+2.2 and float(w[0]) not in used),None)
        hits=[]
        if cast is not None:
            used.add(cast)
            hits=[s for s in d[p,'OB_SPELL'] if s[5]==name and cast-.006<=float(s[0])<=cast+3.15]
        waves=[s for s in hits if int(s[2])<0];foes=[s for s in hits if int(s[2])>=0]
        kills=set()
        for q in waves:
            for z in d[p,'OB_END']:
                if z[1]==q[1] and abs(float(q[0])-float(z[0]))<.003 and int(z[2])==3-p and int(z[4])!=-1:
                    kills.add(int(q[1]))
        yield dict(match=row['match'],policy=row['policy'],p=p,hero=row['hero'],foe=row['opponent'],time=round(t,3),step=int(step),tech=key,
            v=float(value),cs=int(expected),near=int(other),poke=int(hero),mana=float(mana),cast=int(cast is not None),
            lead=round(cast-t,4) if cast else -1,hit_units=len(set(a[1] for a in waves)),hit_heroes=len(set(a[1] for a in foes)),
            damage=round(sum(float(s[4]) for s in foes),1),hits=len(kills),any=int(bool(kills)),
            confirmed=int(bool(kills) and bool(foes)),whiff=int(not hits),actual=round(len(kills)+.003*sum(float(s[4]) for s in foes),4))
def report(label,save=True):
    data=[a for r,d in events(rows(label)) for a in link(r,d)]
    if data:
        if save:write_csv(BASE/label/'arc.csv',data)
        table(data,'tech','cs poke cast hit_units hits any hit_heroes damage confirmed whiff actual')
    return data
if __name__=='__main__':
    for k in sys.argv[1:]:report(k)
