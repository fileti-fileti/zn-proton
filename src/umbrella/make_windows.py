#!/usr/bin/env python3
"""Make CP2K umbrella-window run dirs for one proton-transfer channel (Part C of
docs/phase0-event-audit.md).

Run with the `analysis` env from the repo root, on a clean tree:
  python -I src/umbrella/make_windows.py --channel E1 --set <legacy set dir> \
      --donor 392 --hyd 394 --acceptor 25 --mode frames --frames 2757:3956 \
      --out runs/umbrella/E1
  python -I src/umbrella/make_windows.py --channel E2 ... --mode chain --frame 2198 ...

Atom indices are 0-based (as in the Q0a outputs); the CP2K input gets them 1-based.
--mode frames: each window starts from the frame of the given range whose δ is nearest δ0.
--mode chain: the window nearest the frame's δ starts from that frame; every other window
  takes, at run time, the last frame of its neighbour toward the start (submit_chain.sh
  submits them with Slurm dependencies).
--test-steps N: write only <out>/test-w<δ0>/ with N steps, for the window given by
  --test-window, to check the input and measure the time per step.
--host amd: the windows run on the old AMD nodes n09-n11 (batch partition) in the owner's
  layout there, one rank per physical core. CP2K stops itself at WALLTIME and the job
  restarts it from UMB-1.restart (EXT_RESTART; dumped every MD step, as CP2K writes none
  at a WALLTIME stop: test job 4491) until the last step, moving each stopped
  part's outputs to part<N>/. A window's trajectory is part1/, part2/, ... and then the
  files left in the window dir; a step written twice keeps its later copy.
--walltime S: WALLTIME of each part with --host amd (default 36000 s; smaller only to test
  the restart).
The CP2K module and partition come from configs/machines/<machine>.yaml.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "analysis", "phase0"))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import q0a_audit as q  # noqa: E402
import machine_config  # noqa: E402

CHANNEL_SEED = {"E1": 1100, "E2": 1200, "E3": 1300}
GRID = [round(-0.7 + 0.1 * i, 2) for i in range(17)]          # δ0, Å
KINDS = {"C": "q4", "O": "q6", "N": "q5", "H": "q1", "Zn": "q12", "Cl": "q7"}
NTASKS, PARTITION, NODE = 112, "EPYC_9734", "n12"              # owner, 2026-12-01
STEPS = 1500                                                   # owner, 2026-12-01
# --host amd (owner, 2026-12-02): n09, n10, n11 (n01-n08 do not run CP2K); one rank per
# physical core, read on the node (64 on n09/n10, job 4489: 30.1 s/step; 48 on n11, as the
# owner's job 4358); parts of 10 h, as in ~/Eudes-Jordan/aimd_xgnt.sh (WALL=36000).
AMD_PARTITION, AMD_EXCLUDE, AMD_WALL, AMD_MAXPARTS = "batch", "n[01-06],n08", 36000, 6
# SUBMIT_AMD asks --ntasks=96: the smallest node of the pool (n11, 96 CPUs; 128 kept the
# jobs off n11); --exclusive gives the whole node and mpirun uses one rank per core.

INPUT = """&GLOBAL
  PROJECT UMB
  RUN_TYPE MD
{walltime}  PRINT_LEVEL LOW
  SEED {seed}
&END GLOBAL

&FORCE_EVAL
  METHOD Quickstep
  &DFT
    BASIS_SET_FILE_NAME BASIS_MOLOPT
    POTENTIAL_FILE_NAME POTENTIAL
    &MGRID
      CUTOFF 400
      REL_CUTOFF 40
      NGRIDS 4
    &END MGRID
    &QS
      EPS_DEFAULT 1.0E-12
      EXTRAPOLATION PS
      EXTRAPOLATION_ORDER 3
    &END QS
    &SCF
      SCF_GUESS ATOMIC
      MAX_SCF 30
      EPS_SCF 1.0E-7
      &OT
        PRECONDITIONER FULL_KINETIC
        MINIMIZER DIIS
      &END OT
      &OUTER_SCF
        MAX_SCF 20
        EPS_SCF 1.0E-7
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
      ABC {L:.4f} {L:.4f} {L:.4f}
    &END CELL
    &COORD
      @INCLUDE COORD.xyz
    &END COORD
    &COLVAR
      &DISTANCE_FUNCTION
        ATOMS {d} {h} {a} {h}
        COEFFICIENT -1.0
      &END DISTANCE_FUNCTION
    &END COLVAR
{kinds}
  &END SUBSYS
&END FORCE_EVAL

&MOTION
  &CONSTRAINT
    &COLLECTIVE
      COLVAR 1
      INTERMOLECULAR
      TARGET [angstrom] {d0:.2f}
      &RESTRAINT
        K [kcalmol*angstrom^-2] 60
      &END RESTRAINT
    &END COLLECTIVE
  &END CONSTRAINT
  &MD
    ENSEMBLE NVT
    STEPS {steps}
    TIMESTEP 0.5
    TEMPERATURE 300
    &THERMOSTAT
      TYPE NOSE
      &NOSE
        TIMECON 100.0
      &END NOSE
    &END THERMOSTAT
  &END MD
  &PRINT
    &TRAJECTORY
      FORMAT XYZ
      &EACH
        MD 1
      &END EACH
    &END TRAJECTORY
    &FORCES
      UNIT eV/angstrom
      &EACH
        MD 1
      &END EACH
    &END FORCES
    &VELOCITIES
      &EACH
        MD 1
      &END EACH
    &END VELOCITIES
    &RESTART
      BACKUP_COPIES 3
      &EACH
        MD {restart_each}
      &END EACH
    &END RESTART
  &END PRINT
&END MOTION
"""

KIND = """    &KIND {el}
      BASIS_SET DZVP-MOLOPT-SR-GTH
      POTENTIAL GTH-PBE-{q}
    &END KIND"""

SUBMIT = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition={partition}
#SBATCH --nodes=1
#SBATCH --nodelist={node}
#SBATCH --ntasks={ntasks}
#SBATCH --cpus-per-task=1
#SBATCH --time={time}
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit {head}" >> commit_at_start.txt
module purge
module load {module}
export OMP_NUM_THREADS=${{SLURM_CPUS_PER_TASK:-1}}
{chain}mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i UMB.inp -o UMB.out
"""

SUBMIT_AMD = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition={partition}
#SBATCH --nodes=1
#SBATCH --exclude={exclude}
#SBATCH --exclusive
#SBATCH --ntasks=96
#SBATCH --cpus-per-task=1
#SBATCH --mem=0
#SBATCH --time={time}
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail
shopt -s nullglob
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit {head}" >> commit_at_start.txt
module purge
module load {module}
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 STACKSIZE=1G LIBXSMM_DEFAULT_QUANTIZATION=1
nc=$(( $(nproc --all) / 2 ))
sib=$(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list)
[[ $sib == "0,$nc" ]] || {{ echo "cpu0 siblings $sib, $nc cores: check the pinning"; exit 1; }}
{chain}laststep() {{ {{ cat part*/UMB-1.ener UMB-1.ener 2>/dev/null || true; }} | awk '!/^#/ && $1 > s {{s = $1}} END {{print s + 0}}'; }}
parts=(part*)
part=${{#parts[@]}}
while (( $(laststep) < {steps} )); do
    before=$(laststep)
    inp=UMB.inp
    if [[ -f UMB-1.restart ]]; then
        part=$((part + 1))
        (( part <= {maxparts} )) || {{ echo "more than {maxparts} parts"; exit 1; }}
        mkdir part$part
        for f in UMB.out UMB-1.ener UMB-pos-1.xyz UMB-vel-1.xyz UMB-frc-1.xyz; do
            if [[ -f $f ]]; then mv $f part$part/; fi
        done
        cp UMB-1.restart part$part/
        # on restart CP2K counts STEPS from the restart step (test job 4493): ask for the rest
        sed -e 's/SCF_GUESS ATOMIC/SCF_GUESS RESTART/' \\
            -e "s/^\\( *STEPS\\) .*/\\1 $(( {steps} - before ))/" UMB.inp > UMB-part.inp
        printf '&EXT_RESTART\\n  RESTART_FILE_NAME part%d/UMB-1.restart\\n&END EXT_RESTART\\n' $part >> UMB-part.inp
        inp=UMB-part.inp
    elif (( part > 0 )) || [[ -f UMB-1.ener ]]; then
        echo "outputs present but no UMB-1.restart: not starting again from step 0"; exit 1
    fi
    echo "$(date "+%F %T") from step $before with $inp, $nc ranks" >> commit_at_start.txt
    rc=0
    taskset -c 0-$((nc - 1)) mpirun -np $nc --bind-to none --mca opal_set_max_sys_limits 1 \\
        --mca btl ^openib cp2k.psmp -i $inp -o UMB.out || rc=$?
    echo "$(date "+%F %T") cp2k exit $rc, last step $(laststep)" >> commit_at_start.txt
    (( $(laststep) > before )) || {{ echo "no progress from step $before"; exit 1; }}
done
"""

CHAIN = """if [[ ! -f COORD.xyz ]]; then
    src=../{nb}/UMB-pos-1.xyz
    [[ -s $src ]] || {{ echo "missing $src"; exit 1; }}
    tail -n {natoms} "$src" | awk '{{print $1, $2, $3, $4}}' > COORD.xyz
    echo "COORD.xyz = last frame of $src" >> commit_at_start.txt
fi
"""


def tag(d0):
    return "w%+.2f" % d0


def delta(x, d, h, a, L):
    return (np.linalg.norm(q.mic(x[h] - x[d], L)) - np.linalg.norm(q.mic(x[h] - x[a], L)))


def write_coord(path, sym, x):
    with open(path, "w") as fh:
        for s, (u, v, w) in zip(sym, x):
            fh.write("  %-2s %20.10f %20.10f %20.10f\n" % (s, u, v, w))


def main(argv=None):
    ap = argparse.ArgumentParser(description="umbrella window run dirs")
    ap.add_argument("--channel", required=True, choices=sorted(CHANNEL_SEED))
    ap.add_argument("--set", required=True, help="legacy AIMD set dir")
    ap.add_argument("--donor", type=int, required=True)
    ap.add_argument("--hyd", type=int, required=True)
    ap.add_argument("--acceptor", type=int, required=True)
    ap.add_argument("--mode", required=True, choices=["frames", "chain"])
    ap.add_argument("--frames", help="first:last production frames (mode frames)")
    ap.add_argument("--frame", type=int, help="start frame (mode chain)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--test-steps", type=int, default=0)
    ap.add_argument("--test-window", type=float, default=0.0)
    ap.add_argument("--host", choices=["n12", "amd"], default="n12")
    ap.add_argument("--walltime", type=int, default=AMD_WALL, help="s per part (--host amd)")
    args = ap.parse_args(argv)

    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"], text=True).strip():
        sys.exit("refusing: the repo tree is not clean")
    machine = machine_config.detect()
    cfg = machine_config.load(machine)
    module = cfg["modules"]["cp2k"]
    partition = AMD_PARTITION if args.host == "amd" else PARTITION
    if partition not in cfg["partitions"]:
        sys.exit("partition %s not in configs/machines/%s.yaml" % (partition, machine))
    walltime = "  WALLTIME %d\n" % args.walltime if args.host == "amd" else ""
    # CP2K writes no restart file at a WALLTIME stop (test job 4491): dump every step on amd
    restart_each = 1 if args.host == "amd" else 100

    setdir = os.path.abspath(os.path.expanduser(args.set))
    L = q.read_cell(os.path.join(setdir, "PRODUCTION.out"))
    sym, steps, times, pos, _ = q.read_xyz(os.path.join(setdir, "PRODUCTION-pos-1.xyz"))
    d, h, a = args.donor, args.hyd, args.acceptor
    if (sym[d], sym[h]) != ("O", "H"):
        sys.exit("donor/H are %s/%s, expected O/H" % (sym[d], sym[h]))
    kinds = "\n".join(KIND.format(el=el, q=KINDS[el]) for el in sorted(set(sym)))
    grid = [args.test_window] if args.test_steps else GRID

    if args.mode == "frames":
        f0, f1 = (int(v) for v in args.frames.split(":"))
        dl = np.array([delta(pos[f], d, h, a, L) for f in range(f0, f1 + 1)])
        start = {d0: f0 + int(np.abs(dl - d0).argmin()) for d0 in grid}
        neighbour = {}
    else:
        dstart = delta(pos[args.frame], d, h, a, L)
        i0 = int(np.abs(np.array(GRID) - dstart).argmin())
        start = {GRID[i0]: args.frame}
        neighbour = {GRID[i]: GRID[i - 1] for i in range(i0 + 1, len(GRID))}
        neighbour.update({GRID[i]: GRID[i + 1] for i in range(0, i0)})
        if args.test_steps:
            start, neighbour = {args.test_window: args.frame}, {}

    os.makedirs(args.out, exist_ok=True)
    made = []
    for k, d0 in enumerate(grid):
        name = ("test-" if args.test_steps else "") + tag(d0)
        wdir = os.path.join(args.out, name)
        os.makedirs(wdir, exist_ok=False)
        seed = CHANNEL_SEED[args.channel] + (99 if args.test_steps else GRID.index(d0))
        with open(os.path.join(wdir, "UMB.inp"), "w") as fh:
            fh.write(INPUT.format(seed=seed, L=L, d=d + 1, h=h + 1, a=a + 1, d0=d0,
                                  steps=args.test_steps or STEPS, kinds=kinds,
                                  walltime=walltime, restart_each=restart_each))
        meta = {"channel": args.channel, "delta0": d0, "seed": seed, "set": setdir,
                "donor": d, "H": h, "acceptor": a, "acceptor_element": sym[a],
                "commit": head, "argv": sys.argv, "machine": machine, "host": args.host,
                "date": datetime.datetime.now().isoformat(timespec="seconds")}
        chain = ""
        if d0 in start:
            f = start[d0]
            write_coord(os.path.join(wdir, "COORD.xyz"), sym, pos[f])
            meta.update(start_frame=f, start_time_fs=float(times[f]),
                        start_delta=round(float(delta(pos[f], d, h, a, L)), 4))
        else:
            meta.update(start_from=tag(neighbour[d0]))
            chain = CHAIN.format(nb=tag(neighbour[d0]), natoms=len(sym))
        jobname = "%s%s" % (args.channel, name)
        time = "03:00:00" if args.test_steps else "7-00:00:00"
        if args.host == "amd":
            script = SUBMIT_AMD.format(name=jobname, partition=partition, exclude=AMD_EXCLUDE,
                                       time=time, head=head, module=module, chain=chain,
                                       steps=args.test_steps or STEPS, maxparts=AMD_MAXPARTS)
        else:
            script = SUBMIT.format(name=jobname, partition=partition, node=NODE, ntasks=NTASKS,
                                   head=head, module=module, time=time, chain=chain)
        with open(os.path.join(wdir, "submit.sh"), "w") as fh:
            fh.write(script)
        with open(os.path.join(wdir, "window.json"), "w") as fh:
            json.dump(meta, fh, indent=1)
        made.append(meta)

    if not args.test_steps:
        # submission order and dependencies (run only after the owner's ok)
        lines = ["#!/bin/bash", "set -euo pipefail", 'cd "$(dirname "$0")"', "declare -A J",
                 '[[ -z "$(git -C %s status --porcelain)" ]] || '
                 '{ echo "refusing: the repo tree is not clean"; exit 1; }' % REPO,
                 'echo "# $(date "+%%F %%T") submitted from commit $(git -C %s rev-parse HEAD)"'
                 % REPO]
        order = sorted(start) + [g for g in GRID if g in neighbour and g > max(start)] \
            + [g for g in reversed(GRID) if g in neighbour and g < min(start)]
        for d0 in order:
            dep = ""
            if d0 in neighbour:
                dep = '--dependency=afterok:${J[%s]} ' % tag(neighbour[d0])
            lines.append('J[%s]=$(cd %s && sbatch --parsable %ssubmit.sh)' % (tag(d0), tag(d0), dep))
            lines.append('echo "%s ${J[%s]}"' % (tag(d0), tag(d0)))
        with open(os.path.join(args.out, "submit_all.sh"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
    for m in made:
        print(m["channel"], tag(m["delta0"]), "start", m.get("start_frame", m.get("start_from")),
              "delta", m.get("start_delta", ""))


if __name__ == "__main__":
    main()
