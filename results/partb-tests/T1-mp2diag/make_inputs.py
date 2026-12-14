#!/usr/bin/env python3
"""pB-T1 MP2 diagnostic: 4 variants of the T1 RI-MP2 input (2 x 2).

Base: ../T1/E1_d-0.70_mp2_ccgrb-t_c800.inp (made by src/partb/make_cluster_job.py at 9630ed8;
job 4621, MP2 energy broken: journal 2026-12-11, Problems).
Axes:
  ERI_METHOD  os  (as T1)  |  gpw  (the CP2K 2024.1 DEFAULT for RI-MP2, per its input doc:
              "for MP2 and RI-MP2: GPW in any case"); WFC_GPW at its defaults
  SCF         ot  (as T1)  |  diag (&DIAGONALIZATION STANDARD, ADDED_MOS -1, default mixing)
Common to all 4 (no effect on the energy expected):
  - SCF_GUESS RESTART from a copy of the T1 converged HF wavefunction (saves the HF time);
  - &PRINT &OVERLAP_CONDITION (1-norm estimate and diagonalization): basis linear dependence;
  - &PRINT &MO eigenvalues: occupied for ot; all 792 for diag.
Each replacement must match exactly once in the base, else nothing is written.
Run from the repo root (runs/ is a symlink out of the repo), on a clean tree:
  python3 -I runs/phase0/partB/tests/T1-mp2diag/make_inputs.py
"""
import datetime
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
T1 = os.path.join(HERE, "..", "T1")
BASE = "E1_d-0.70_mp2_ccgrb-t_c800"
COORD = "coord_E1_d-0.70.xyz"
WFN_SRC = BASE + "-RESTART.wfn"
WFN = "hf_T1-RESTART.wfn"
NAO = 792      # T1 output: "Number of orbital functions: 792"
MODULE = "cp2k/2024.1-gcc-12.2.0-iy4ur5k"
VARIANTS = [("os", "ot"), ("gpw", "ot"), ("os", "diag"), ("gpw", "diag")]

OT_BLOCK = """      &OT
        PRECONDITIONER FULL_KINETIC
        MINIMIZER DIIS
      &END OT
"""
DIAG_BLOCK = """      ADDED_MOS -1
      &DIAGONALIZATION
        ALGORITHM STANDARD
      &END DIAGONALIZATION
"""
PRINT = """    &END XC
    &PRINT
      &OVERLAP_CONDITION ON
        1-NORM T
        DIAGONALIZATION T
      &END OVERLAP_CONDITION
      &MO ON
        EIGENVALUES T
{range}      &END MO
    &END PRINT
"""

SUBMIT = """#!/bin/bash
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
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit {commit}" >> commit_at_start.txt
module purge
module load {module}
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export MKL_NUM_THREADS=$SLURM_CPUS_PER_TASK
export STACKSIZE=1G
export LIBXSMM_DEFAULT_QUANTIZATION=1
rc_all=0
for inp in {inputs}; do
  out="${{inp%.inp}}.out"
  if [[ -e "$out" ]]; then echo "$out exists: skipped" >> commit_at_start.txt; continue; fi
  t0=$(date +%s); rc=0
  echo "$(date "+%F %T") start $inp" >> commit_at_start.txt
  mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i "$inp" -o "$out" || rc=$?
  echo "$(date "+%F %T") $inp exit $rc wall $(( $(date +%s) - t0 )) s" >> commit_at_start.txt
  [[ $rc -eq 0 ]] || rc_all=$rc
done
exit $rc_all
"""


def sub(text, old, new):
    n = text.count(old)
    if n != 1:
        raise ValueError("%d matches (need 1) for: %r" % (n, old[:60]))
    return text.replace(old, new)


def variant(base, eri, scf):
    tag = "%s_%s" % (eri, scf)
    t = sub(base, "  PROJECT %s\n" % BASE, "  PROJECT %s_%s\n" % (BASE, tag))
    t = sub(t, "    AUTO_BASIS RI_AUX LARGE\n",
            "    AUTO_BASIS RI_AUX LARGE\n    WFN_RESTART_FILE_NAME %s\n" % WFN)
    t = sub(t, "      SCF_GUESS ATOMIC\n", "      SCF_GUESS RESTART\n")
    if scf == "diag":
        t = sub(t, OT_BLOCK, DIAG_BLOCK)
    rng = "        MO_INDEX_RANGE 1 %d\n" % NAO if scf == "diag" else ""
    t = sub(t, "    &END XC\n", PRINT.format(range=rng))
    if eri == "gpw":
        t = sub(t, "          ERI_METHOD OS\n", "          ERI_METHOD GPW\n")
    return "%s_%s.inp" % (BASE, tag), t


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main():
    repo = subprocess.check_output(["git", "rev-parse", "--show-toplevel"],
                                   universal_newlines=True).strip()
    commit = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"],
                                     universal_newlines=True).strip()
    if subprocess.check_output(["git", "-C", repo, "status", "--porcelain"],
                               universal_newlines=True).strip():
        print("refusing: the repo tree is dirty", file=sys.stderr)
        return 1
    with open(os.path.join(T1, BASE + ".inp")) as fh:
        base = fh.read()
    made = [variant(base, e, s) for e, s in VARIANTS]   # all checked before any write
    for name, _ in made:
        if os.path.exists(os.path.join(HERE, name)):
            print("refusing: %s exists" % name, file=sys.stderr)
            return 1
    for name, text in made:
        with open(os.path.join(HERE, name), "w") as fh:
            fh.write(text)
    shutil.copyfile(os.path.join(T1, COORD), os.path.join(HERE, COORD))
    shutil.copyfile(os.path.join(T1, WFN_SRC), os.path.join(HERE, WFN))
    with open(os.path.join(HERE, "submit.sh"), "w") as fh:
        fh.write(SUBMIT.format(commit=commit, module=MODULE,
                               inputs=" ".join(n for n, _ in made)))
    os.chmod(os.path.join(HERE, "submit.sh"), 0o755)
    job = {"what": "pB-T1 MP2 diagnostic, 2 x 2 (ERI_METHOD os|gpw x SCF ot|diag)",
           "commit": commit, "date": datetime.datetime.now().isoformat(timespec="seconds"),
           "host_made": socket.gethostname(), "host": "n12",
           "layout": "112 MPI x 2 OpenMP, --mem=0 (as T1)", "module": MODULE,
           "base_input": os.path.join("..", "T1", BASE + ".inp"),
           "base_input_sha256": sha256(os.path.join(T1, BASE + ".inp")),
           "restart_wfn_from": os.path.join("..", "T1", WFN_SRC),
           "restart_wfn_sha256": sha256(os.path.join(HERE, WFN)),
           "coord_sha256": sha256(os.path.join(HERE, COORD)),
           "inputs": [n for n, _ in made]}
    with open(os.path.join(HERE, "job.json"), "w") as fh:
        json.dump(job, fh, indent=1)
    for n, _ in made:
        print(n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
