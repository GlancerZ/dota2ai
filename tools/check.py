"""Run from any directory. No Steam, network, training job or historical log required."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
MID = OUT / "dota-mid-hl08"


def run(path, *args):
    print(f"\n== {path.relative_to(ROOT)} {' '.join(args)} ==", flush=True)
    env = dict(os.environ, OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
    subprocess.run([sys.executable, "-B", str(path), *args], cwd=path.parent, env=env, check=True)


def main():
    if not __debug__ or os.getenv("PYTHONOPTIMIZE"):
        sys.exit("Please enable Python assertions.")
    for path in [*OUT.rglob("*.py"), *Path(__file__).parent.glob("*.py")]:
        compile(path.read_bytes(), str(path), "exec")
    run(OUT / "dota-rl/test_config.py")
    run(OUT / "dota-rl/lane/test_lane.py")
    run(OUT / "dota-mid-hl05/portable.py")
    run(OUT / "dota-mid-hl05/solo_verify.py", "test", "trio93")
    run(ROOT / "tools/check_runtime.py")
    run(ROOT / "tools/solo.py", "check")
    run(MID / "test_pool8.py")
    run(MID / "test_pool_commit.py")
    print("\nOffline checks passed.")


if __name__ == "__main__":
    main()
