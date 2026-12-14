#!/bin/bash
#SBATCH --job-name=pB-T1d
#SBATCH --partition=EPYC_9734
#SBATCH --nodes=1
#SBATCH --nodelist=n12
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=2
#SBATCH --mem=0
#SBATCH --time=0-04:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit 47d0e19514d3123a1a65d5dbb2a0d2585c81395d" >> commit_at_start.txt
module purge
module load cp2k/2024.1-gcc-12.2.0-iy4ur5k
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export MKL_NUM_THREADS=$SLURM_CPUS_PER_TASK
export STACKSIZE=1G
export LIBXSMM_DEFAULT_QUANTIZATION=1
rc_all=0
for inp in E1_d-0.70_mp2_ccgrb-t_c800_os_ot.inp E1_d-0.70_mp2_ccgrb-t_c800_gpw_ot.inp E1_d-0.70_mp2_ccgrb-t_c800_os_diag.inp E1_d-0.70_mp2_ccgrb-t_c800_gpw_diag.inp; do
  out="${inp%.inp}.out"
  if [[ -e "$out" ]]; then echo "$out exists: skipped" >> commit_at_start.txt; continue; fi
  t0=$(date +%s); rc=0
  echo "$(date "+%F %T") start $inp" >> commit_at_start.txt
  mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$inp" -o "$out" || rc=$?
  echo "$(date "+%F %T") $inp exit $rc wall $(( $(date +%s) - t0 )) s" >> commit_at_start.txt
  [[ $rc -eq 0 ]] || rc_all=$rc
done
exit $rc_all
