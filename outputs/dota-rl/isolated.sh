#!/bin/bash
# Runs once per srun rank. Do not export the submitter's shell or mount the user's home.
set -euo pipefail
# The Linux game launcher specifies a finite 2 MiB soft stack limit.
ulimit -Ss 2048
t=${DRL_TMP:?}
printf -v relative 'c%d/slot%03d' "$1" "$SLURM_PROCID"
mkdir "$t/$relative"
/usr/bin/python3 -B "$t/setup.py" slot "$t/$relative"
if [[ $DRL_MODE == lane || $DRL_MODE == prime ]]; then
  cp --remove-destination "$t/lane-plans/$SLURM_PROCID/"*.lua "$t/$relative/game/dota/scripts/vscripts/bots/"
fi
args=(--unshare-all --die-with-parent --new-session --hostname local-sim
  --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/sbin /sbin
  --symlink usr/lib /lib --symlink usr/lib64 /lib64
  --proc /proc --dev /dev --tmpfs /tmp --dir /etc
  --ro-bind /etc/ld.so.cache /etc/ld.so.cache
  --ro-bind "$t/passwd" /etc/passwd --ro-bind "$t/hosts" /etc/hosts
  --ro-bind /sys/devices/system/cpu /sys/devices/system/cpu
  --ro-bind "${DRL_PACKS:?}" /packs --ro-bind "$t" /work
  --bind "$t/$relative" "/work/$relative" --chdir /work
  --clearenv --setenv PATH /usr/bin:/usr/sbin --setenv HOME /tmp --setenv USER sim
  --setenv LANG C.UTF-8 --setenv PYTHONDONTWRITEBYTECODE 1
  --setenv DRL_BASE /empty --setenv DRL_TMP /work --setenv DRL_GAME /packs)
for k in SLURM_PROCID DRL_MODE DRL_SEC DRL_SPEED OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS BLIS_NUM_THREADS NUMEXPR_NUM_THREADS MALLOC_ARENA_MAX; do
  args+=(--setenv "$k" "${!k}")
done
cg=$(awk -F: '$1=="0" {print $3}' /proc/self/cgroup)
if [[ "$cg" = */step_* ]]; then
  step="/sys/fs/cgroup/${cg#/}"
  step="${step%/user/*}"
  for f in memory.current memory.peak; do
    [[ ! -r "$step/$f" ]] || args+=(--ro-bind "$step/$f" "/stats/$f")
  done
fi
exec bwrap "${args[@]}" -- /usr/bin/python3 -u /work/worker.py "$1"
