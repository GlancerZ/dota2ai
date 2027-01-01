"""Offline unit tests. No engine, login, network or Slurm job required."""
from pathlib import Path
import os
import tempfile
import subprocess
import shutil
import unittest
from unittest.mock import patch
import numpy as np
from cache import map_one
from ppo import initial, gae, update, gradient, sigmoid, check, D, balanced_weights
from learn import schedule, parse, generate, ROLES, evaluate, timing


def run_lua(code):
    if shutil.which("lua"):
        return subprocess.check_output(["lua", "-"], input=code, text=True)
    from lupa.lua51 import LuaRuntime
    vm = LuaRuntime()
    lines = []
    vm.globals().capture = lines.append
    vm.execute(r"""
        function print(...)
            local fields = {}
            for i=1,select('#',...) do fields[i]=tostring(select(i,...)) end
            capture(table.concat(fields,'\t')..'\n')
        end
    """)
    vm.execute(code)
    return "".join(lines)


def compile_lua(path):
    if shutil.which("luac"):
        subprocess.run(["luac", "-p", str(path)], check=True)
    else:
        from lupa.lua51 import LuaRuntime
        LuaRuntime().compile(path.read_text())


class Unit(unittest.TestCase):
    def test_mapped_assets(self):
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'DRL_GAME':temp}):
            root=Path(temp)/'dota'
            root.mkdir()
            (root/'pak01_000.vpk').write_bytes(bytes(range(256))*64)
            area,n=map_one(('dota/pak01_000.vpk',[(10,400),(4096,8192)]))
            try:
                self.assertEqual(n,390+4096)
                self.assertEqual(area[4100],4)
                with self.assertRaises(TypeError): area[0]=1
            finally:
                area.close()
            with self.assertRaises(ValueError): map_one(('../unrelated',[]))

    def test_reaction(self):
        folder=Path(__file__).resolve().parent
        code=(folder/'reaction.lua').read_text()+'\n'+(folder/'test_reaction.lua').read_text()
        run_lua(code)

    def test_rosters(self):
        model=initial()
        for seed in range(25):
            a,b=schedule(seed,2,180,model)
            self.assertEqual(a['rosters'][2],b['rosters'][3])
            names=a['rosters'][2]+a['rosters'][3]
            self.assertEqual(set(names),set(ROLES))
            self.assertEqual([ROLES[x] for x in names],list(range(1,6))*2)
            x,y=schedule(seed,2,180,model,model)
            self.assertEqual(x['rosters'],y['rosters'])
            self.assertEqual(x['candidate']+y['candidate'],5)
            self.assertEqual(x['seed'],y['seed'])

    def test_trace_and_isolation(self):
        plan=schedule(17,2,180,initial())[0]
        lines=[]
        for i,name in enumerate(plan['rosters'][2]+plan['rosters'][3]):
            tag=f'{i} {2+i//5} {name}'
            lines.extend([f'LANE_START {tag} 0 0',f'LANE_STEP {tag} 120 0 1 0.28905050 1 0 0 0 0 0 0 0 0',
                          f'LANE_END {tag} 180 {i}'])
        rows,g=parse('\n'.join(lines),plan,0)
        self.assertEqual(g['total_hits'],45)
        adv,_=gae(np.array(rows),np.zeros(D))
        np.testing.assert_allclose(adv,np.arange(10))
        with self.assertRaises(ValueError): parse('\n'.join(lines[:-1]),plan,0)
        with self.assertRaises(ValueError): parse('\n'.join(lines+[lines[-1]]),plan,0)

    def test_update_and_kl(self):
        # Artificial transitions with known reward. Test sign, never use as match evidence.
        x=np.zeros((512,D+6))
        x[:,0]=np.arange(512)
        x[:,2]=1
        x[:,3]=x[:,4]=np.arange(512)%2
        x[:,5]=sigmoid(-.9)
        x[:,6]=1
        actor,stats=update(initial(),x)
        self.assertGreater(actor['actor'][0],-.9)
        self.assertLessEqual(stats['mean_kl'],.055)
        self.assertLessEqual(stats['passes'],4.)
        self.assertEqual(actor,update(initial(),x)[0])
        with self.assertRaises(ValueError): update(actor,x)
        with self.assertRaises(ValueError): check(dict(initial(),actor=[float('nan')]*D))
        x[:,2]=0
        with self.assertRaises(ValueError): update(initial(),x)

    def test_clipping(self):
        x=np.zeros((2,D))
        x[:,0]=1
        actor=np.zeros(D)
        g=gradient(x,np.array([1.,0.]),np.array([.25,.25]),np.array([1.,-1.]),actor,0)
        np.testing.assert_allclose(g,0)
        g=gradient(x,np.array([1.,0.]),np.array([.25,.25]),np.array([-1.,1.]),actor,0)
        self.assertLess(g[0],0)

    def test_aux_balance(self):
        x=np.zeros((10,D))
        x[:2,2]=1
        x[2:,1]=1.5
        w=balanced_weights(x)
        self.assertEqual(w[:2].sum(),w[2:].sum())
        self.assertTrue(np.all(w<=5))
        np.testing.assert_allclose(balanced_weights(x[2:]),1.)

    def test_eval(self):
        games=[dict(candidate_team=i,team_hits={2:13,3:9}) for i in [2,3]]
        self.assertEqual(evaluate(games)['pairs_tied'],1)

    def test_generated_lua(self):
        plan=schedule(17,2,180,initial())[0]
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'bot'
            generate(folder,plan)
            for file in folder.glob('*.lua'):
                compile_lua(file)
            for t in [2,3]:
                test='''GAME_STATE_HERO_SELECTION=2
function GetGameState() return 2 end
function GetTeam() return %d end
function DotaTime() return 0 end
function GetTeamPlayers(t) return {0,1,2,3,4} end
function IsPlayerBot(i) return true end
function GetSelectedHeroName(i) return "" end
function SelectHero(i,x) print(x) end
'''%t
                test+=(folder/'hero_selection.lua').read_text()+'\nThink()\n'
                trace=run_lua(test)
                self.assertEqual(trace.splitlines()[-5:],['npc_dota_hero_'+h for h in plan['rosters'][t]])

    def test_lua_roundtrip(self):
        # Test only the contract between Lua actions and Python, with a fake clock and creep.
        plan=schedule(42,2,180,initial())[0]
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'bot'
            generate(folder,plan)
            pieces=[]
            for i,hero in enumerate(plan['rosters'][2]+plan['rosters'][3]):
                script='''
local t,lh=0,0
GAME_STATE_GAME_IN_PROGRESS=5
TEAM_RADIANT=2
LANE_MID,LANE_BOT,LANE_TOP=2,3,1
function GetTeam() return %d end
function GetGameState() return 5 end
function DotaTime() return t end
function IsHeroAlive(id) return t>0 end
function GetUnitToUnitDistance(a,b) return 120 end
local bot={}
function GetBot() return bot end
function bot:GetPlayerID() return %d end
function bot:GetUnitName() return "npc_dota_hero_%s" end
function bot:GetLastHits() return lh end
function bot:IsAlive() return true end
function bot:IsChanneling() return false end
function bot:IsStunned() return false end
function bot:IsHexed() return false end
function bot:IsDisarmed() return false end
function bot:GetSecondsPerAttack() return 1.4 end
function bot:GetAttackRange() return 160 end
function bot:GetAttackPoint() return .35 end
function bot:GetAttackDamage() return 50 end
function bot:Action_AttackUnit(target,once) lh=lh+1 end
function bot:Action_ClearActions(stop) end
local unit={}
function unit:CanBeSeen() return true end
function unit:IsAlive() return true end
function unit:IsInvulnerable() return false end
function unit:GetLocation() return {x=0,y=0,z=0} end
function unit:GetHealth() return 40 end
function unit:GetActualIncomingDamage(v,k) return v end
function bot:GetNearbyLaneCreeps() return {unit} end
'''%(2+i//5,i,hero)
                script+=(folder/'bot_generic.lua').read_text()
                script+='\nfor j=0,5460 do t=j/30; Think() end\n'
                pieces.append(run_lua(script))
        rows,game=parse(''.join(pieces),plan,0)
        self.assertTrue(all(0<t<.2 for t in game['start_times'].values()))
        delay=timing(''.join(pieces),plan)
        self.assertGreaterEqual(delay['min_ms'],plan['reaction'])
        self.assertLessEqual(delay['max_ms'],plan['reaction']+plan['jitter']+34)
        with self.assertRaises(ValueError): timing('LANE_DELAY 0 attack 250 235.000 1',plan)
        self.assertGreater(game['total_hits'],0)
        self.assertEqual(sum(row[3] for row in rows),game['total_hits'])
        model,stats=update(initial(),np.array(rows))
        self.assertEqual(stats['samples'],len(rows))
        self.assertGreater(model['actor'][0],initial()['actor'][0])


if __name__=='__main__':
    unittest.main()
