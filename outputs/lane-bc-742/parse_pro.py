"""Export one causal observation per retained professional hero order, before packet entity deltas."""
import gzip,json,sys,math,collections,hashlib
from pathlib import Path
from gem.parser import ReplayParser
from gem.state.entities import EntityOp
from gem.proto.dota_usermessages_pb2 import CDOTAUserMsg_SpectatorPlayerUnitOrders as Order, DOTA_UM_SpectatorPlayerUnitOrders
from gem.extractors._snapshots import _pos,team_data_field
from gem.proto.dota_commonmessages_pb2 import (DOTA_UNIT_ORDER_MOVE_TO_POSITION as MOVE, DOTA_UNIT_ORDER_ATTACK_TARGET as ATK,
    DOTA_UNIT_ORDER_HOLD_POSITION as HOLD,DOTA_UNIT_ORDER_STOP as STOP)

class Game(ReplayParser):
    def __init__(self,path):
        super().__init__(path)
        self.entities={}; self.teams={}; self.counts=collections.Counter()
        self.rows=[]; self.latest={}; self.scores={}
        self.on_entity(self.observe)
        self.on_game_start(self.begin)
        self.stop_after_tick(90000)
    def begin(self,t):
        self.start=t
        self.stop_after_tick(t+30*180)
    def observe(self,e,op):
        if op==EntityOp.UPDATED: return
        cls=e.get_class_name()
        if cls=='CDOTA_BaseNPC_Creep_Lane':
            if op & (EntityOp.LEFT|EntityOp.DELETED): self.entities.pop(e.index,None)
            else: self.entities[e.index]=e
        if cls in ('CDOTA_DataRadiant','CDOTA_DataDire'): self.teams[2 if 'Radiant' in cls else 3]=e
    def _dispatch_inner(self,k,p):
        if k==DOTA_UM_SpectatorPlayerUnitOrders and hasattr(self,'start') and self.tick>=self.start:
            self.order(Order.FromString(p))
        super()._dispatch_inner(k,p)
