"""Compare assembled Lua and seed parameters with the original HL08 run."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
sys.path.insert(0, str(OUT / "dota-mid-hl08"))
import field8 as field
import journal8 as journal
import plan8 as plan
import train6
import network
import torch


def parity():
    vm = field.lib.LuaRuntime()
    raw = json.loads(field.hl.read("temporal.json"))
    net = train6.Temporal().eval()
    net.load_state_dict({k: torch.tensor(raw[k.replace(".", "_")]) for k in net.state_dict()})
    predict = vm.execute(field.hl.temporal() + "\nreturn predict")
    actor = network.Actor().load("a03").eval()
    snippet = field.b.read("options.lua").split("    local function lowest", 1)[0]
    code = snippet.replace("__ACTOR__", field.b.lua(json.loads(journal.START.read_bytes())))
    infer = vm.execute(code + "\n    return infer\nend)()\nreturn agent")
    assert sum(p.numel() for p in net.parameters()) == 2660
    assert sum(p.numel() for p in actor.parameters()) == 917
    torch.manual_seed(843)
    with torch.inference_mode():
        hist = torch.rand(32, 4, 22)
        x = torch.rand(32, 32)
        expected = torch.sigmoid(net(hist))
        actual = [predict(vm.table_from(row.tolist(), recursive=True)) for row in hist]
        actual = torch.tensor([[y[i] for i in range(1, 5)] for y in actual])
        q = torch.tensor([[infer(vm.table_from(row.tolist()), i) for i in range(1, 6)] for row in x])
        diffs = [(actual - expected).abs().max().item(), (q - actor(x)).abs().max().item()]
        assert max(diffs) < 1e-5, diffs
        print("Lua / PyTorch max absolute errors (forecast, policy)", diffs)


def main():
    actors = field.init()
    w = json.loads(journal.START.read_bytes())
    code, _ = plan.version(w, actors)
    plan.version(w, actors, w)
    reference = json.loads((ROOT / "docs/hl08/reference.json").read_bytes())
    actual = dict(plan.check(), batch=plan.BATCH, heroes=list(field.BOTS),
                  eval_rounds=sorted(plan.EVAL), engine=7031,
                  input=field.sha(journal.START.read_bytes()),
                  actors=field.sha(journal.encode(actors)), policy=field.sha(code.encode()),
                  shop=field.sha(field.hl.player().encode()),
                  lab=field.sha(field.hl.laboratory().encode()),
                  observer=field.sha(field.hl.observer().encode()))
    assert actual == reference, {k for k in actual.keys() | reference.keys() if actual.get(k) != reference.get(k)}
    print("Seed, actor configs, Lua programs and schedule match HL08")
    parity()
    with TemporaryDirectory() as temp:
        field.lib.TEMP = field.hl.TEMP = Path(temp)
        field.hl.deploy(1, "dry")
        env = field.lib.engine.C
        assert (env / "config00.lua").read_bytes() == (field.lib.original / "config00.lua").read_bytes()
        assert (env / "lane/player.lua").read_text() == field.hl.player()
        assert (env / "observer.lua").read_text() == field.hl.observer()
    sys.path.insert(0, str(OUT / "lane-bc-742"))
    from model import Policy, FEATURES
    from dataset import N, T
    with torch.inference_mode():
        bc = Policy().eval()
        assert sum(p.numel() for p in bc.parameters()) == 49976
        logits, *rest = bc(torch.zeros(2, T, N, FEATURES), torch.ones(2, T, N, dtype=torch.bool))
        assert logits.shape == (2, T, 4) and all(torch.isfinite(x).all() for x in [logits, *rest])
    print("Isolated deployment and historical BC forward pass OK")


if __name__ == "__main__":
    main()
