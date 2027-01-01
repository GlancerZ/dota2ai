#!/bin/bash
# A 6-core allocation runs 3 matches, using disjoint groups of 1, 2 and 3 CPUs.
set -euo pipefail
cd "${DRL_TMP:?}"
mkdir -p "${DRL_OUT:?}"
declare -a pids
echo "$(date -Is) simultaneous benchmark, speed=$DRL_SPEED window=$DRL_SEC"
for c in 3 2 1; do
    mkdir "c$c"
    srun --exact --exclusive --nodes=1 --ntasks=1 --cpus-per-task="$c" --cpu-bind=cores \
        /bin/bash "$DRL_TMP/isolated.sh" "$c" >"$DRL_OUT/$c-core.log" 2>&1 &
    pids[$c]=$!
done
rc=0
for c in 3 2 1; do
    wait "${pids[$c]}" || rc=1
    /usr/bin/python3 report.py "$c" 1 || rc=1
done
/usr/bin/python3 - "$DRL_OUT/summary.json" <<'PY'
from pathlib import Path
import sys,json
data=json.loads(Path(sys.argv[1]).read_text())
cpus = [c for step in data['steps'].values() for worker in step['workers'] for c in worker['affinity']]
if len(cpus)!=6 or len(set(cpus))!=6:
    raise SystemExit('Affinity check failed for simultaneous comparison')
print('Isolated CPUs', cpus)
PY
exit "$rc"
