"""Grid-aligned professional observations. World state at t, command window [t+8,t+12) ticks."""
from parse_pro import Game, Path, sys, json, collections, hashlib, gzip, math, _pos, team_data_field, MOVE,ATK,HOLD,STOP
from gem.state.entities import EntityOp

class Timeline(Game):
    def __init__(self,path):
        self.ctls={};self.orders={};self.windows={};self.horn=None
        super().__init__(path)
        self._on_packet_end(self.record)
    def begin(self,t):
        self.horn=t
        super().begin(t)
    def observe(self,e,op):
        super().observe(e,op)
        if op!=EntityOp.UPDATED and e.get_class_name()=='CDOTAPlayerController':
            if op & (EntityOp.LEFT|EntityOp.DELETED):self.ctls.pop(e.index,None)
            else:self.ctls[e.index]=e
    def assigned(self,ctl):
        e=self.entity_manager.find_by_handle(ctl.get('m_hAssignedHero') or -1)
        if e and e.active and e.get_class_name().startswith('CDOTA_Unit_Hero_') and e.get('m_iPlayerID')==ctl.get('m_nPlayerID') and e.get('m_iPlayerID') in range(10):
            return e
    def order(self,o):
        self.counts['raw']+=1
        if o.entindex not in self.ctls or o.queue:return
        e=self.assigned(self.ctls[o.entindex])
        if not e or e.index not in o.units:return
        pid=e.get('m_iPlayerID')
        t=self.tick-self.start-8
        if not 0<=t<5392:return
        key=(t//4*4,pid)
        # Record last non-queued order of the window. Other action types are never relabeled as idle.
        kind={MOVE:'move',ATK:'attack',STOP:'wait',HOLD:'wait'}.get(o.order_type,'other')
        if len(o.units)!=1:kind='other'
        c=self.entity_manager.find(o.target_index) if kind=='attack' else None
        uid=str(c.index)+'/'+str(c.serial) if c else None
        if key in self.orders:self.counts['coalesced']+=1
        self.orders[key]=(self.tick,kind,uid,o.position.x,o.position.y,o.order_type)
    def record(self,tick):
        if self.horn is None:return
        t=tick-self.start
        if t<0 or t%4 or t>=5392:return
        if len(self.teams)!=2:return
        visible={2:[],3:[]}
        for i,c in self.entities.items():
            team=5-(c.get('m_iTeamNum') or 0)
            if team not in visible or not c.active or (c.get('m_iHealth') or 0)<=0:continue
            bits=self.teams[team].get_uint64(f'm_bNPCVisibleState.{i>>6:04d}')
            if bits is None or not bits&(1<<(i&63)):continue
            cp=_pos(c)
            if cp: visible[team].append((str(i)+'/'+str(c.serial),cp,c.get('m_iHealth'),c.get('m_iMaxHealth')))
        for ctl in self.ctls.values():
            e=self.assigned(ctl)
            if not e or (e.get('m_iHealth') or 0)<=0 or _pos(e) is None:continue
            team=e.get('m_iTeamNum'); pid=e.get('m_iPlayerID')
            if team not in self.teams:continue
            data=self.teams[team];x,y=_pos(e)
            slot=next((s for s in range(5) if data.get(team_data_field(s,'m_nPlayerID'))==pid),None)
            if slot is None:continue
            units=[]
            for uid,(a,b),h,m in visible[team]:
                d=math.hypot(a-x,b-y)
                if d<=1300:units.append([uid,h,m,round(a-x,3),round(b-y,3),round(d,3),None])
            self.windows[t,pid]=dict(player=pid,hero=e.get_class_name()[16:].lower(),team=team,tick=tick,
              t=round(t/30,4),hits=data.get(team_data_field(slot,'m_iLastHitCount')),xy=[x-16384,y-16384],
              hp=e.get('m_iHealth'),maxhp=e.get('m_iMaxHealth'),units=units,range=e.get('m_iAttackRange'),
              damage=((e.get('m_iDamageMin') or 0)+(e.get('m_iDamageMax') or 0))/2)
    def align(self):
        for key,r in sorted(self.windows.items()):
            ct,kind,uid,x,y,code=self.orders.get(key,(None,'idle',None,0,0,0))
            if ct:assert 8<=ct-r['tick']<=11
            j=0;dx=dy=0.
            if kind=='attack':
                j=next((i+1 for i,u in enumerate(r['units']) if u[0]==uid),0)
                if not j:kind='other'
            if kind=='move':
                dx,dy=x-r['xy'][0],y-r['xy'][1]
                if math.hypot(dx,dy)<1:kind='other'
            r.update(kind=kind,choice=j,move=[round(dx,3),round(dy,3)],order_tick=ct,order=code)
            self.counts[kind]+=1
            self.rows.append(r)

def export(path):
    game=Timeline(path);game.parse();game.align()
    assert not game.parse_error and game.tick>=game.start+5400, (path,game.parse_error)
    names={r['player']:r['hero'] for r in game.rows}
    assert len(names)==10 and all(r['hero']==names[r['player']] for r in game.rows),(names,game.counts)
    meta=json.loads(path.with_suffix('.json').read_text())
    assert int(path.stem)==meta['match_id']
    out=Path('data');out.mkdir(exist_ok=True)
    name='pro-'+path.stem
    info=dict(match_id=meta['match_id'],league=meta['league']['name'],teams=[(meta.get(k+'_team') or {}).get('name') or ('unknown_'+k) for k in ('radiant','dire')],
              players=names,counts=game.counts,sha256=hashlib.file_digest(path.open('rb'),'sha256').hexdigest(),start=game.start,last=game.tick)
    with gzip.open(out/(name+'.jsonl.gz'),'wt',compresslevel=2) as f:
        for r in game.rows:f.write(json.dumps(r,separators=(',',':'))+'\n')
    (out/(name+'.json')).write_text(json.dumps(info,indent=2))
    print(name,info['teams'],game.counts,flush=True)
if __name__=='__main__':
    for p in sys.argv[1:]:export(Path(p))
