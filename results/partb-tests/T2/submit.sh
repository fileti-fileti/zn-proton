#!/bin/bash
#SBATCH --job-name=pB-T2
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
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit d5056d8decd2bc403510fdd0f28e2b1c9fc54f8c" >> commit_at_start.txt
module purge
module load cp2k/2024.1-gcc-12.2.0-iy4ur5k
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export MKL_NUM_THREADS=$SLURM_CPUS_PER_TASK
export STACKSIZE=1G
export LIBXSMM_DEFAULT_QUANTIZATION=1
rc_all=0
for inp in E1_d-0.70_pbe-d3_tzv2p_c400-60.inp E1_d+0.70_pbe-d3_tzv2p_c400-60.inp E1_d-0.70_pbe-d3_tzv2p_c600-60.inp E1_d+0.70_pbe-d3_tzv2p_c600-60.inp E1_d-0.70_pbe-d3_tzv2p_c800-60.inp E1_d+0.70_pbe-d3_tzv2p_c800-60.inp E1_d-0.70_pbe-d3_tzv2p_c1000-60.inp E1_d+0.70_pbe-d3_tzv2p_c1000-60.inp E1_d-0.70_pbe-d3_tzv2p_c800-40.inp E1_d+0.70_pbe-d3_tzv2p_c800-40.inp E1_d-0.70_pbe-d3_tzv2p_c800-80.inp E1_d+0.70_pbe-d3_tzv2p_c800-80.inp E1_d-0.70_pbe-d3_tzv2p_c800-60_m4.inp E1_d+0.70_pbe-d3_tzv2p_c800-60_m4.inp E1_d-0.70_pbe-d3_tzv2p_c800-60_m8.inp E1_d+0.70_pbe-d3_tzv2p_c800-60_m8.inp E1_d-0.70_pbe-d3_tzv2p_c800-60_m10.inp E1_d+0.70_pbe-d3_tzv2p_c800-60_m10.inp E1_d-0.70_revpbe-d3_tzv2p_c800-60.inp E1_d-0.70_blyp-d3_tzv2p_c800-60.inp E1_d-0.70_pbe0-d3_tzv2p_c800-60.inp E1_d-0.70_pbe0-d3_tzv2p_admm_c800-60.inp E1_d-0.70_revpbe0-d3_tzv2p_c800-60.inp E1_d-0.70_revpbe0-d3_tzv2p_admm_c800-60.inp E1_d-0.70_b3lyp-d3_tzv2p_c800-60.inp E1_d-0.70_b3lyp-d3_tzv2p_admm_c800-60.inp E1_d-0.70_hf_ccgrb-t_c600-60.inp E1_d+0.70_hf_ccgrb-t_c600-60.inp E1_d-0.70_hf_ccgrb-t_c800-60.inp E1_d+0.70_hf_ccgrb-t_c800-60.inp E1_d-0.70_hf_ccgrb-t_c1000-60.inp E1_d+0.70_hf_ccgrb-t_c1000-60.inp E1_d-0.70_hf_ccgrb-t_c1200-60.inp E1_d+0.70_hf_ccgrb-t_c1200-60.inp E1_d-0.70_mp2_ccgrb-t_c800-60.inp E1_d+0.70_mp2_ccgrb-t_c800-60.inp E1_d-0.70_mp2_ccgrb-t_c800-60_w450-50.inp E1_d+0.70_mp2_ccgrb-t_c800-60_w450-50.inp E1_d-0.70_mp2_ccgrb-t_c800-60_w600-50.inp E1_d+0.70_mp2_ccgrb-t_c800-60_w600-50.inp E1_d-0.70_mp2_ccgrb-t_c800-60_riS.inp E1_d+0.70_mp2_ccgrb-t_c800-60_riS.inp E1_d-0.70_mp2_ccgrb-t_c800-60_riM.inp E1_d+0.70_mp2_ccgrb-t_c800-60_riM.inp E1_d-0.70_mp2_ccgrb-t_c800-60_m8.inp E1_d+0.70_mp2_ccgrb-t_c800-60_m8.inp E1_d-0.70_rpa_ccgrb-t_c800-60_q8.inp E1_d+0.70_rpa_ccgrb-t_c800-60_q8.inp E1_d-0.70_rpa_ccgrb-t_c800-60.inp E1_d+0.70_rpa_ccgrb-t_c800-60.inp E1_d-0.70_rpa_ccgrb-t_c800-60_q16.inp E1_d+0.70_rpa_ccgrb-t_c800-60_q16.inp; do
  out="${inp%.inp}.out"
  if [[ -e "$out" ]]; then echo "$out exists: skipped" >> commit_at_start.txt; continue; fi
  t0=$(date +%s); rc=0
  echo "$(date "+%F %T") start $inp" >> commit_at_start.txt
  mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$inp" -o "$out" || rc=$?
  echo "$(date "+%F %T") $inp exit $rc wall $(( $(date +%s) - t0 )) s" >> commit_at_start.txt
  [[ $rc -eq 0 ]] || rc_all=$rc
done
exit $rc_all
