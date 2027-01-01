"""On-demand, non-mutating outcome joins. Do not analyze partial blocks as complete tests."""
from profile5 import *
from contrast import tournament
from target_stats import action_summary,calibration
from geometry import geometry
from arc import report as arc_report
from castclock import measure
from arena import BASE,compact
from score import write_csv
import json
def check(label,detail=False):
    folder=BASE/label
    plan=json.loads((folder/'plan.json').read_text())
    a=rows(label)
    assert len(a)==len(plan['cases'])*2
    left,right=(s['policy'] for s in plan['cases'][0]['sides'])
    t=tournament(label)
    b,c=action_summary(a)
    write_csv(folder/'action_details.csv',b)
    if c:write_csv(folder/'skills.csv',c)
    table(b,'policy','lh deny lh3 xp deaths tp_ok cs_spells hurt1 hurt2 hurt3')
    for pol in [left,right]:
        q=[r for r in b if r['policy']==pol]
        print(pol,'p50 cs3/cs5/dn5/xp5',*[st.median(r[k] for r in q) for k in ('lh3','lh','deny','xp')],'>=25',sum(r['lh']>=25 for r in q),'of',len(q))
        if detail:table(q,'hero','lh deny opp_lh netxp cs_spells deaths')
    if detail:
        geometry(label);arc_report(label);measure(label)
    return b,t
if __name__=='__main__':
    for label in sys.argv[1:]:
        if not label.startswith('-'):check(label,'--detail' in sys.argv)
