#!/bin/bash
#SBATCH --job-name=pB-T5
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --nodelist=n11
#SBATCH --exclusive
#SBATCH --ntasks=96
#SBATCH --cpus-per-task=1
#SBATCH --mem=0
#SBATCH --time=06:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit 46b41862f8ba0a0a7b80643472e6e89ecfb07881" >> commit_at_start.txt
module purge
module load cp2k/2024.1-gcc-12.2.0-iy4ur5k
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 STACKSIZE=1G LIBXSMM_DEFAULT_QUANTIZATION=1
nc=$(( $(nproc --all) / 2 ))
sib=$(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list)
[[ $sib == "0,$nc" ]] || { echo "cpu0 siblings $sib, $nc cores: check the pinning"; exit 1; }
rc_all=0
for inp in E3_d+0.00_pbe0-d3_tzv2p_admm_c800-60_pl.inp E3_d+0.70_pbe0-d3_tzv2p_admm_c800-60_pl.inp; do
  out="${inp%.inp}.out"
  if [[ -e "$out" ]]; then echo "$out exists: skipped" >> commit_at_start.txt; continue; fi
  t0=$(date +%s); rc=0
  echo "$(date "+%F %T") start $inp" >> commit_at_start.txt
  taskset -c 0-$((nc - 1)) mpirun -np $nc --bind-to none --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$inp" -o "$out" || rc=$?
  echo "$(date "+%F %T") $inp exit $rc wall $(( $(date +%s) - t0 )) s" >> commit_at_start.txt
  [[ $rc -eq 0 ]] || rc_all=$rc
done
exit $rc_all
