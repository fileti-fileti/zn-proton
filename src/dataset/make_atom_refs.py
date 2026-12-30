#!/usr/bin/env python3
"""Job dir for the isolated-atom energies (MACE E0s) at the label level.

One single point per element of the 16:49:17 cell (H C N O Cl Zn), neutral, ground-state
multiplicity, UKS. The input is the legacy label input with the MD, forces and stress parts
removed: PBE-D3, DZVP-MOLOPT-SR-GTH, GTH-PBE, 650/65 Ry, NGRIDS 4, EPS_DEFAULT 1e-12, OT DIIS
FULL_KINETIC, EPS_SCF 1e-7 (outer 1e-6), the same 17.8594 A periodic cell (same grid), atom at
the cell centre. Why DFT and not a fit: with one composition the energies fix only one
combination of the six E0s.
Layout: n09 (default), n10 or n11 whole node, as src/partb/make_cluster_job.py --host amd.
Standard library only (Python >= 3.6). From the repo root, on a clean tree:
  python3 -I src/dataset/make_atom_refs.py --out runs/dataset/atom-refs-v1
"""
import argparse
import datetime
import json
import os
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "partb")]
from label_map import git_state  # noqa: E402
import make_cluster_job as mk  # noqa: E402

CELL = "17.8594"
# element: (valence electrons of GTH-PBE, 2S+1 of the atomic ground state)
ATOMS = {"H": (1, 2), "C": (4, 3), "N": (5, 4), "O": (6, 3), "Cl": (7, 2), "Zn": (12, 1)}
INPUT = """&GLOBAL
  PROJECT atom_{el}
  RUN_TYPE ENERGY
  PRINT_LEVEL LOW
&END GLOBAL
&FORCE_EVAL
  METHOD Quickstep
  &DFT
    BASIS_SET_FILE_NAME BASIS_MOLOPT
    POTENTIAL_FILE_NAME POTENTIAL
    UKS
    CHARGE 0
    MULTIPLICITY {mult}
    &MGRID
      CUTOFF 650
      NGRIDS 4
      REL_CUTOFF 65
    &END MGRID
    &QS
      EPS_DEFAULT 1.0E-12
    &END QS
    &SCF
      SCF_GUESS ATOMIC
      MAX_SCF 100
      &OT
        PRECONDITIONER FULL_KINETIC
        MINIMIZER DIIS
      &END OT
      EPS_SCF 1.0E-7
      &OUTER_SCF
        MAX_SCF 200
        EPS_SCF 1.0E-6
      &END OUTER_SCF
    &END SCF
    &XC
      &XC_FUNCTIONAL PBE
      &END XC_FUNCTIONAL
      &vdW_POTENTIAL
        DISPERSION_FUNCTIONAL PAIR_POTENTIAL
        &PAIR_POTENTIAL
          TYPE DFTD3
          PARAMETER_FILE_NAME dftd3.dat
          REFERENCE_FUNCTIONAL PBE
        &END PAIR_POTENTIAL
      &END vdW_POTENTIAL
    &END XC
  &END DFT
  &SUBSYS
    &CELL
      ABC {cell} {cell} {cell}
    &END CELL
    &COORD
      {el} {half} {half} {half}
    &END COORD
    &KIND {el}
      BASIS_SET DZVP-MOLOPT-SR-GTH
      POTENTIAL GTH-PBE-q{q}
    &END KIND
  &END SUBSYS
&END FORCE_EVAL
"""


def input_text(el):
    q, mult = ATOMS[el]
    return INPUT.format(el=el, mult=mult, q=q, cell=CELL, half="%.4f" % (float(CELL) / 2))


def make(out, commit, nodelist, walltime):
    mk.check_host("amd", nodelist, [], walltime)
    os.makedirs(out)
    inputs = ["atom_%s.inp" % el for el in ATOMS]
    for el, inp in zip(ATOMS, inputs):
        with open(os.path.join(out, inp), "w") as fh:
            fh.write(input_text(el))
    path = os.path.join(out, "submit.sh")
    with open(path, "w") as fh:
        fh.write(mk.HEAD["amd"].format(name="atom-refs", walltime=walltime, nodelist=nodelist)
                 + mk.BODY.format(commit=commit, module=mk.MODULE, env=mk.ENV["amd"],
                                  mpirun=mk.MPIRUN["amd"], inputs=" ".join(inputs)))
    os.chmod(path, 0o755)
    with open(os.path.join(out, "job.json"), "w") as fh:
        json.dump({"argv": sys.argv, "commit": commit, "host_made": socket.gethostname(),
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "nodelist": nodelist, "module": mk.MODULE, "cell_A": CELL,
                   "atoms": {el: {"valence": q, "multiplicity": m}
                             for el, (q, m) in ATOMS.items()}}, fh, indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, help="job dir (must not exist)")
    ap.add_argument("--nodelist", default="n09")
    ap.add_argument("--walltime", default="02:00:00")
    a = ap.parse_args(argv)
    commit, dirty = git_state()
    if dirty or os.path.exists(a.out):
        print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                else a.out + " exists"), file=sys.stderr)
        return 1
    make(a.out, commit, a.nodelist, a.walltime)
    print("wrote %s: %s" % (a.out, " ".join(sorted(os.listdir(a.out)))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
