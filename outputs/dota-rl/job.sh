#!/bin/bash
set -euo pipefail
umask 077
ulimit -c 0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MALLOC_ARENA_MAX=2 PYTHONDONTWRITEBYTECODE=1
export DRL_TMP="${SLURM_TMPDIR:?}/drl-$SLURM_JOB_ID" DRL_OUT="$DRL_BASE/runs/$SLURM_JOB_ID"
mkdir -p "$DRL_TMP" "$DRL_OUT"
cd "$DRL_CODE"
echo "$(date -Is) $(hostname) mode=$DRL_MODE job=$SLURM_JOB_ID cpus=$SLURM_CPUS_ON_NODE mem-per-cpu=$SLURM_MEM_PER_CPU"
if [[ "$DRL_MODE" != check ]]; then
  exec 8>"$DRL_BASE/installer/install.lock"
  flock -s -n 8 || { echo 'An installation is in progress'; exit 1; }
fi
cp read_index.py compare.sh clock.lua prefetch.py setup.py worker.py report.py isolated.sh "$DRL_TMP/"
if [[ "$DRL_MODE" == lane ]]; then
    cp -R lane "$DRL_TMP/"
    if ! python -B -c 'import numpy' 2>/dev/null; then module load python/3.11 scipy-stack/2024a; fi
    python -B -c 'import numpy; print("NumPy",numpy.__version__)'
fi
cd "$DRL_TMP"
export TMPDIR="$DRL_TMP"
export DRL_PACKS="$DRL_GAME"
if [[ "$DRL_IO" == local ]]; then export DRL_PACKS="$DRL_TMP/packs"; fi
printf 'sim:x:%s:%s:sim:/tmp:/bin/sh\n' "$(id -u)" "$(id -g)" >passwd
printf '127.0.0.1 localhost local-sim\n::1 localhost\n' >hosts
command -v bwrap >/dev/null || { echo 'bubblewrap not found, refusing to launch'; exit 1; }
if [[ "$DRL_IO" == shared && ( "$DRL_MODE" != lane || "${DRL_MAPPED:-0}" != 1 ) ]]; then
  /usr/bin/python3 prefetch.py &
  prefetch_pid=$!
fi
/usr/bin/python3 -u setup.py stage
if [[ -n "${prefetch_pid:-}" ]]; then wait "$prefetch_pid" || echo "Optional prefetch failed"; fi
if [[ "$DRL_MODE" = compare ]]; then exec /bin/bash compare.sh; fi
if [[ "$DRL_MODE" = lane ]]; then exec python -Bu lane/learn.py; fi
steps=("$SLURM_CPUS_PER_TASK")
if [[ "$DRL_MODE" = check ]]; then steps=(1 2); fi
if [[ "$DRL_MODE" = pilot ]]; then steps=(3 2 1); fi
rc=0
fast_fail=1
if [[ "$DRL_MODE" = run ]]; then fast_fail=0; fi
parent_out="$DRL_OUT"
for ((wave=1;wave<=DRL_WAVES;wave++)); do
 if ((DRL_WAVES>1)); then
   export DRL_OUT="$parent_out/wave-$wave"
   mkdir "$DRL_OUT"
 fi
 for c in "${steps[@]}"; do
  n=$((SLURM_NTASKS*SLURM_CPUS_PER_TASK/c))
  echo "$(date -Is) slots=$n cpus-per-slot=$c"
  mkdir "$DRL_TMP/c$c"
  srun --exact --nodes=1 --ntasks="$n" --cpus-per-task="$c" --cpu-bind=cores --kill-on-bad-exit="$fast_fail" \
       /bin/bash "$DRL_TMP/isolated.sh" "$c" || rc=1
  /usr/bin/python3 report.py "$c" "$n" || rc=1
  if ((rc)) && [[ "$DRL_MODE" != pilot ]]; then exit "$rc"; fi
  if ((wave<DRL_WAVES)); then
    # Only discard this completed wave's private directories inside SLURM_TMPDIR.
    /usr/bin/python3 -c 'import sys,shutil; shutil.rmtree("c"+str(int(sys.argv[1])))' "$c"
  fi
 done
done
if [[ "$DRL_MODE" == sample && "$DRL_IO" == shared && "$rc" == 0 ]]; then
  /usr/bin/python3 read_index.py || echo 'Read index unchanged'
fi
exit "$rc"
