#!/bin/bash
#SBATCH --job-name=E1bench-amd
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --nodelist=n10
#SBATCH --exclusive
#SBATCH --ntasks=128
#SBATCH --cpus-per-task=1
#SBATCH --mem=0
#SBATCH --time=05:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
# Time per MD step of the E1 umbrella test input (UMB.inp + COORD.xyz of job 4436, 20 steps;
# 24.0 s/step at 112 MPI on n12) on an old AMD node of the batch partition, in the owner's
# n09/n10 layout (~/Eudes-Jordan/bench2_xgnt.sh: physical cores 0-63 only, taskset, 1 thread):
#   A-64:  one window, 64 ranks on cores 0-63;
#   B-32a/B-32b: two windows at once, 32 ranks each on cores 0-31 and 32-63.
# Submit from the run dir that holds UMB.inp and COORD.xyz. Read the result as the mean of
# column 7 of UMB-1.ener over steps 2-20 in each subdir.
set -uo pipefail
cd "$SLURM_SUBMIT_DIR"
module purge
module load cp2k/2024.1-gcc-12.2.0-iy4ur5k
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 STACKSIZE=1G LIBXSMM_DEFAULT_QUANTIZATION=1
hostname
lscpu | grep -E 'Model name|^Socket|^NUMA node[0-9]'
NC=$(( $(nproc --all) / 2 ))
sib=$(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list)
[ "$sib" = "0,$NC" ] || { echo "cpu0 siblings $sib, expected 0,$NC: check the pinning"; exit 1; }

run() (   # subdir first_core nranks (subshell: the cd stays local)
  mkdir -p "$1" && cp UMB.inp COORD.xyz "$1"/ && cd "$1" || exit 1
  taskset -c "$2-$(( $2 + $3 - 1 ))" mpirun -np "$3" --bind-to none \
    --mca opal_set_max_sys_limits 1 --mca btl ^openib \
    cp2k.psmp -i UMB.inp -o UMB.out > mpi.log 2>&1
  echo "$(date '+%F %T') $1: $(grep -q 'PROGRAM ENDED' UMB.out && echo OK || echo FAILED)"
)

run A-64 0 64
run B-32a 0 32 &
run B-32b 32 32 &
wait
