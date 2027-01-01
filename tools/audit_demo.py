"""Read a private .dem locally and summarize orders, positions and runes."""
import argparse,collections,math,json,gzip
from pathlib import Path
from gem.parser import ReplayParser
from gem.state.entities import EntityOp
from gem.extractors._snapshots import _pos
from gem.extractors.runes import RuneExtractor
from gem.proto.dota_usermessages_pb2 import CDOTAUserMsg_SpectatorPlayerUnitOrders as Order, DOTA_UM_SpectatorPlayerUnitOrders
from gem.proto.dota_commonmessages_pb2 import DOTA_UNIT_ORDER_PICKUP_RUNE as PICK
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('demo', type=Path)
parser.add_argument('--out', type=Path, help='Optional new .json.gz file for event coordinates')
args = parser.parse_args()

class Audit(ReplayParser):
 def __init__(self):
    super().__init__(args.demo)
    self.on_game_start(self.begins)
    self.on_entity(self.observe)
    self.history=collections.defaultdict(list)
    self.orders=collections.Counter()
    self.start=None;self.couriers=set(); self.pickups=[]
    self.runes=RuneExtractor()
    self.runes.attach(self)
 def begins(self,t):
    self.start=t
 def observe(self,e,op):
    c=e.get_class_name()
    if 'Courier' in c:self.couriers.add(c)
    hero=c.startswith('CDOTA_Unit_Hero_')
    if not hero and c!='CDOTA_BaseNPC_Creep_Lane':return
    pos=_pos(e)
    if not pos:return
    loc=[round(x-16384,2) for x in pos]
    yaw=e.get('CBodyComponent.m_angRotation') if hero else None
    self.history[str(e.index)].append((self.tick,*loc,e.get('m_iHealth'),yaw,e.get('m_iTeamNum'), c if hero else 'creep',int(op)))
 def _dispatch_inner(self,k,p):
    if k==DOTA_UM_SpectatorPlayerUnitOrders:
        o=Order.FromString(p)
        self.orders[o.order_type]+=1
        if o.order_type==PICK:self.pickups.append(self.tick)
    super()._dispatch_inner(k,p)
a=Audit();a.parse()
print(a.parse_error,'start',a.start,'end',a.tick,'courier classes',a.couriers, 'orders',a.orders,'rune orders',a.pickups)
if a.parse_error: raise SystemExit('Replay parsing failed')
runes=a.runes.finalize()
print('runes',len(runes))
for r in runes:print(r)
for idx,obs in a.history.items():
 if obs[0][6]!='creep':print(idx,len(obs),obs[len(obs)//2],obs[-1])
if args.out:
    with gzip.open(args.out,'xt') as f:json.dump(dict(rows=a.history,start=a.start,end=a.tick,runes=[[r.spawn_tick,r.end_tick,r.rune_type,r.x,r.y,r.outcome] for r in runes]),f)
