#!/usr/bin/env python3
"""Make one CP2K job dir of Part B cluster single points (docs/phase0-event-audit.md, Part B).

Each --calc CHANNEL:GRID:LEVEL:CUTOFF:REL_CUTOFF adds one input, run in the order given:
  - coordinates: that frame of <clusters>/<CHANNEL>.xyz (partb_clusters.py), xyz file;
  - cell: cubic, PERIODIC NONE, wavelet Poisson solver; edge = the largest extent along x, y
    or z over the channel's 9 frames + 2 x margin (Å), rounded up to 0.5 Å; the same edge
    for every frame of a channel; &CENTER_COORDINATES;
  - charge and multiplicity from the cluster file;
  - SCF as the legacy label input (OT DIIS, FULL_KINETIC, EPS_SCF 1e-7, outer 1e-6,
    SCF_GUESS ATOMIC, EPS_DEFAULT 1e-12, NGRIDS 4).
Levels (LEVELS below):
  pbe-d3_dzvp  the label level: PBE, DFTD3 pair potential (PBE reference), DZVP-MOLOPT-SR-GTH,
               GTH-PBE (BASIS_MOLOPT, POTENTIAL), as ~/zinco-ml/reftraj/300/set-1/REFTRAJ.inp;
  mp2_ccgrb-t  HF + RI-MP2, ccGRB-T (BASIS_ccGRB_UZH) with GTH-PBE (POTENTIAL_UZH; the module
               has no GTH-HF for Cl or Zn), RI basis AUTO_BASIS RI_AUX LARGE, ERI_METHOD OS
               (non-periodic), HFX MAX_MEMORY and MP2 MEMORY per MPI rank as below.
Host n12: the owner's reference layout (~/prussian-blue/cubo/dataset/cubo222/submit_FM_test.sh):
112 MPI x 2 OpenMP, --mem=0, EPYC_9734. Inputs run one after another; each start, exit and
wall time goes to commit_at_start.txt.

Standard library only (Python >= 3.6). From the repo root, on a clean tree:
  python3 -I src/partb/make_cluster_job.py --clusters runs/phase0/partB/clusters \
      --out runs/phase0/partB/tests/T1 --name pB-T1 --margin 6.0 \
      --calc E1:-0.70:pbe-d3_dzvp:650:65 --calc E1:-0.70:mp2_ccgrb-t:800:60
"""
import argparse
import datetime
import json
import math
import os
import socket
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODULE = "cp2k/2024.1-gcc-12.2.0-iy4ur5k"
Q = {"H": 1, "C": 4, "N": 5, "O": 6, "Cl": 7, "Zn": 12}
HF_MEM_MIB = 6000           # per MPI rank; n12 has ~1.5 TB for 112 ranks
MP2_MEM_MIB = 4000          # per MPI rank

D3 = """      &vdW_POTENTIAL
        DISPERSION_FUNCTIONAL PAIR_POTENTIAL
        &PAIR_POTENTIAL
          TYPE DFTD3
          PARAMETER_FILE_NAME dftd3.dat
          REFERENCE_FUNCTIONAL PBE
        &END PAIR_POTENTIAL
      &END vdW_POTENTIAL
"""
LEVELS = {
    "pbe-d3_dzvp": {
        "basis_file": "BASIS_MOLOPT", "potential_file": "POTENTIAL", "dft_extra": "",
        "basis": lambda el: "DZVP-MOLOPT-SR-GTH", "potential": lambda el: "GTH-PBE-q%d" % Q[el],
        "xc": "      &XC_FUNCTIONAL PBE\n      &END XC_FUNCTIONAL\n" + D3},
    "mp2_ccgrb-t": {
        "basis_file": "BASIS_ccGRB_UZH", "potential_file": "POTENTIAL_UZH",
        "dft_extra": "    AUTO_BASIS RI_AUX LARGE\n",
        "basis": lambda el: "ccGRB-T-q%d" % Q[el], "potential": lambda el: "GTH-PBE-q%d" % Q[el],
        "xc": """      &XC_FUNCTIONAL NONE
      &END XC_FUNCTIONAL
      &HF
        FRACTION 1.0
        &SCREENING
          EPS_SCHWARZ 1.0E-10
        &END SCREENING
        &MEMORY
          MAX_MEMORY %d
        &END MEMORY
      &END HF
      &WF_CORRELATION
        MEMORY %d
        &RI_MP2
        &END RI_MP2
        &INTEGRALS
          ERI_METHOD OS
        &END INTEGRALS
      &END WF_CORRELATION
""" % (HF_MEM_MIB, MP2_MEM_MIB)},
}

INPUT = """&GLOBAL
  PROJECT {project}
  RUN_TYPE ENERGY
  PRINT_LEVEL MEDIUM
&END GLOBAL

&FORCE_EVAL
  METHOD Quickstep
  &DFT
    BASIS_SET_FILE_NAME {basis_file}
    POTENTIAL_FILE_NAME {potential_file}
{dft_extra}    CHARGE {charge}
    MULTIPLICITY {multiplicity}
    &MGRID
      CUTOFF {cutoff}
      REL_CUTOFF {rel_cutoff}
      NGRIDS 4
    &END MGRID
    &QS
      EPS_DEFAULT 1.0E-12
    &END QS
    &POISSON
      PERIODIC NONE
      POISSON_SOLVER WAVELET
    &END POISSON
    &SCF
      SCF_GUESS ATOMIC
      MAX_SCF 100
      EPS_SCF 1.0E-7
      &OT
        PRECONDITIONER FULL_KINETIC
        MINIMIZER DIIS
      &END OT
      &OUTER_SCF
        MAX_SCF 200
        EPS_SCF 1.0E-6
      &END OUTER_SCF
    &END SCF
    &XC
{xc}    &END XC
  &END DFT
  &SUBSYS
    &CELL
      ABC {edge:.1f} {edge:.1f} {edge:.1f}
      PERIODIC NONE
    &END CELL
    &TOPOLOGY
      COORD_FILE_NAME {coord}
      COORD_FILE_FORMAT XYZ
      &CENTER_COORDINATES
      &END CENTER_COORDINATES
    &END TOPOLOGY
{kinds}  &END SUBSYS
&END FORCE_EVAL
"""

SUBMIT = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition=EPYC_9734
#SBATCH --nodes=1
#SBATCH --nodelist=n12
#SBATCH --ntasks=112
#SBATCH --cpus-per-task=2
#SBATCH --mem=0
#SBATCH --time={walltime}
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


def read_frames(path):
    """partb_clusters.py xyz -> [(dict from the comment, [(el, x, y, z)])]."""
    out = []
    with open(path) as fh:
        while True:
            head = fh.readline()
            if not head.strip():
                break
            n = int(head)
            kv = dict(t.split("=", 1) for t in fh.readline().split())
            atoms = []
            for _ in range(n):
                s = fh.readline().split()
                atoms.append((s[0], float(s[1]), float(s[2]), float(s[3])))
            out.append((kv, atoms))
    return out


def edge(frames, margin):
    ext = max(max(a[i] for a in atoms) - min(a[i] for a in atoms)
              for _, atoms in frames for i in (1, 2, 3))
    return math.ceil((ext + 2 * margin) * 2) / 2.0, ext


def kinds(level, elements):
    lv = LEVELS[level]
    return "".join("    &KIND %s\n      BASIS_SET %s\n      POTENTIAL %s\n    &END KIND\n"
                   % (el, lv["basis"](el), lv["potential"](el)) for el in elements)


def tag(channel, grid):
    return "%s_d%+.2f" % (channel, float(grid))


def make(clusters, calcs, margin, out, name, commit, walltime):
    """Write the job dir; -> job.json dict. calcs: [(channel, grid, level, cutoff, rel)]."""
    os.makedirs(out)
    edges, inputs, coords, meta = {}, [], {}, []
    for ch, grid, level, cutoff, rel in calcs:
        if level not in LEVELS:
            raise ValueError("unknown level %s" % level)
        path = os.path.join(clusters, ch + ".xyz")
        frames = read_frames(path)
        if ch not in edges:
            edges[ch] = edge(frames, margin)
        hit = [f for f in frames if abs(float(f[0]["grid"]) - float(grid)) < 1e-9]
        if len(hit) != 1:
            raise ValueError("%s: %d frames with grid %s" % (path, len(hit), grid))
        kv, atoms = hit[0]
        t = tag(ch, grid)
        if t not in coords:
            coords[t] = "coord_%s.xyz" % t
            with open(os.path.join(out, coords[t]), "w") as fh:
                fh.write("%d\n%s\n" % (len(atoms), " ".join("%s=%s" % i for i in kv.items())))
                fh.writelines("%s %.10f %.10f %.10f\n" % a for a in atoms)
        lv = LEVELS[level]
        els = sorted({a[0] for a in atoms})
        project = "%s_%s_c%d" % (t, level, cutoff)
        text = INPUT.format(project=project, basis_file=lv["basis_file"],
                            potential_file=lv["potential_file"], dft_extra=lv["dft_extra"],
                            charge=int(kv["charge"]), multiplicity=int(kv["multiplicity"]),
                            cutoff=cutoff, rel_cutoff=rel, xc=lv["xc"], edge=edges[ch][0],
                            coord=coords[t], kinds=kinds(level, els))
        inp = project + ".inp"
        if inp in inputs:
            raise ValueError("calculation given twice: %s" % inp)
        with open(os.path.join(out, inp), "w") as fh:
            fh.write(text)
        inputs.append(inp)
        meta.append({"input": inp, "channel": ch, "grid": float(grid), "level": level,
                     "cutoff_Ry": cutoff, "rel_cutoff_Ry": rel, "edge_A": edges[ch][0],
                     "extent_A": round(edges[ch][1], 4), "charge": int(kv["charge"]),
                     "multiplicity": int(kv["multiplicity"]), "natoms": len(atoms),
                     "window": kv["window"], "step": int(kv["step"])})
    with open(os.path.join(out, "submit.sh"), "w") as fh:
        fh.write(SUBMIT.format(name=name, walltime=walltime, commit=commit, module=MODULE,
                               inputs=" ".join(inputs)))
    os.chmod(os.path.join(out, "submit.sh"), 0o755)
    job = {"argv": sys.argv, "commit": commit, "date": datetime.datetime.now().isoformat(
        timespec="seconds"), "host_made": socket.gethostname(), "host": "n12",
        "layout": "112 MPI x 2 OpenMP, --mem=0", "module": MODULE, "margin_A": margin,
        "clusters": os.path.abspath(clusters), "hf_max_memory_mib": HF_MEM_MIB,
        "mp2_memory_mib": MP2_MEM_MIB, "calcs": meta}
    with open(os.path.join(out, "job.json"), "w") as fh:
        json.dump(job, fh, indent=1)
    return job


def parse_calc(s):
    p = s.split(":")
    if len(p) != 5:
        raise argparse.ArgumentTypeError("CHANNEL:GRID:LEVEL:CUTOFF:REL_CUTOFF, got %s" % s)
    return p[0], p[1], p[2], int(p[3]), int(p[4])


def git_state():
    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"],
                                   universal_newlines=True).strip()
    dirty = subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"],
                                    universal_newlines=True).strip()
    return head, bool(dirty)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--clusters", required=True, help="partb_clusters.py output dir")
    ap.add_argument("--out", required=True, help="job dir (must not exist)")
    ap.add_argument("--name", required=True, help="Slurm job name")
    ap.add_argument("--margin", type=float, required=True, help="vacuum per side, Å")
    ap.add_argument("--walltime", default="2-00:00:00")
    ap.add_argument("--calc", type=parse_calc, action="append", required=True,
                    help="CHANNEL:GRID:LEVEL:CUTOFF:REL_CUTOFF (repeat)")
    a = ap.parse_args(argv)
    commit, dirty = git_state()
    if dirty:
        print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
        return 1
    if os.path.exists(a.out):
        print("refusing: %s exists" % a.out, file=sys.stderr)
        return 1
    try:
        job = make(a.clusters, a.calc, a.margin, a.out, a.name, commit, a.walltime)
    except (OSError, ValueError, KeyError) as e:
        print("FAIL %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 1
    for c in job["calcs"]:
        print("%s: %d atoms, charge %d, edge %.1f A (extent %.2f A)"
              % (c["input"], c["natoms"], c["charge"], c["edge_A"], c["extent_A"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
