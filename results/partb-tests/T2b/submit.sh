#!/bin/bash
#SBATCH --job-name=pB-T2b
#SBATCH --partition=EPYC_9734
#SBATCH --nodes=1
#SBATCH --nodelist=n12
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=2
#SBATCH --mem=0
#SBATCH --time=2-00:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit faf0bc4106fd8b6fd78c8cb3c19073872611ba50" >> commit_at_start.txt
module purge
module load cp2k/2024.1-gcc-12.2.0-iy4ur5k
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export MKL_NUM_THREADS=$SLURM_CPUS_PER_TASK
export STACKSIZE=1G
export LIBXSMM_DEFAULT_QUANTIZATION=1
rc_all=0
for inp in E1_d-0.70_pbe-d3_tzv2p_c600-40_m4.inp E1_d+0.70_pbe-d3_tzv2p_c600-40_m4.inp E1_d-0.70_pbe-d3_tzv2p_c1000-80_m10.inp E1_d+0.70_pbe-d3_tzv2p_c1000-80_m10.inp E2_d-0.70_pbe-d3_tzv2p_c600-40_m4.inp E2_d+0.70_pbe-d3_tzv2p_c600-40_m4.inp E2_d-0.70_pbe-d3_tzv2p_c1000-80_m10.inp E2_d+0.70_pbe-d3_tzv2p_c1000-80_m10.inp E3_d-0.70_pbe-d3_tzv2p_c600-40_m4.inp E3_d+0.70_pbe-d3_tzv2p_c600-40_m4.inp E3_d-0.70_pbe-d3_tzv2p_c1000-80_m10.inp E3_d+0.70_pbe-d3_tzv2p_c1000-80_m10.inp; do
  out="${inp%.inp}.out"
  if [[ -e "$out" ]]; then echo "$out exists: skipped" >> commit_at_start.txt; continue; fi
  t0=$(date +%s); rc=0
  echo "$(date "+%F %T") start $inp" >> commit_at_start.txt
  mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$inp" -o "$out" || rc=$?
  echo "$(date "+%F %T") $inp exit $rc wall $(( $(date +%s) - t0 )) s" >> commit_at_start.txt
  [[ $rc -eq 0 ]] || rc_all=$rc
done
exit $rc_all
