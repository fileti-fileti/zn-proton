#!/usr/bin/env python3
"""Write submit_n12.sh in existing umbrella window dirs, so that they run (or resume) on n12.

  python3 -I src/umbrella/to_n12.py runs/umbrella/v3/E3/w-0.60 runs/umbrella/v2/E2/w-0.10 ...

The script has the n12 layout of make_windows.py (112 MPI x 1 thread, up to 4 windows on the
node; owner, 2026-12-01) and the parts loop of --host amd: while the window has fewer than
1500 steps, the outputs of a stopped run move to partN/ and CP2K restarts with EXT_RESTART
from UMB-1.restart. The step of the restart is read from the restart file (STEP_START_VAL),
not from the energy file: v2 inputs dump the restart every 100 steps only (E2 w-0.10 died at
step 826 with its restart at 800), so the restarted part asks for 1500 - that step; steps
written twice keep their later copy (docs/phase0-event-audit.md, Part C). A chain window
takes COORD.xyz from its neighbour as in its own submit.sh (same neighbour, same atom count).

Inputs (UMB.inp) are not touched. Refuses a dirty repo tree and an existing submit_n12.sh.
Standard library only.
"""
import json
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "scripts"))
import machine_config  # noqa: E402

NTASKS, PARTITION, NODE = 112, "EPYC_9734", "n12"   # as make_windows.py (owner, 2026-12-01)
STEPS, MAXPARTS = 1500, 6                             # as make_windows.py

SUBMIT_N12 = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition={partition}
#SBATCH --nodes=1
#SBATCH --nodelist={node}
#SBATCH --ntasks={ntasks}
#SBATCH --cpus-per-task=1
#SBATCH --time=7-00:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -euo pipefail
shopt -s nullglob
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), submit_n12.sh generated at commit {head}" >> commit_at_start.txt
module purge
module load {module}
export OMP_NUM_THREADS=${{SLURM_CPUS_PER_TASK:-1}}
{chain}laststep() {{ {{ cat part*/UMB-1.ener UMB-1.ener 2>/dev/null || true; }} | awk '!/^#/ && $1 > s {{s = $1}} END {{print s + 0}}'; }}
parts=(part*)
part=${{#parts[@]}}
while (( $(laststep) < {steps} )); do
    last=$(laststep)
    from=0
    inp=UMB.inp
    if [[ -f UMB-1.restart ]]; then
        from=$(awk '/STEP_START_VAL/ {{print $2; exit}}' UMB-1.restart)
        [[ $from =~ ^[0-9]+$ ]] && (( from <= last )) || {{ echo "restart step '$from', last step $last"; exit 1; }}
        part=$((part + 1))
        (( part <= {maxparts} )) || {{ echo "more than {maxparts} parts"; exit 1; }}
        mkdir part$part
        for f in UMB.out UMB-1.ener UMB-pos-1.xyz UMB-vel-1.xyz UMB-frc-1.xyz; do
            if [[ -f $f ]]; then mv $f part$part/; fi
        done
        cp UMB-1.restart part$part/
        # on restart CP2K counts STEPS from the restart step (test job 4493): ask for the rest
        sed -e 's/SCF_GUESS ATOMIC/SCF_GUESS RESTART/' \\
            -e "s/^\\( *STEPS\\) .*/\\1 $(( {steps} - from ))/" UMB.inp > UMB-part.inp
        printf '&EXT_RESTART\\n  RESTART_FILE_NAME part%d/UMB-1.restart\\n&END EXT_RESTART\\n' $part >> UMB-part.inp
        inp=UMB-part.inp
    elif (( part > 0 )) || [[ -f UMB-1.ener ]]; then
        echo "outputs present but no UMB-1.restart: not starting again from step 0"; exit 1
    fi
    echo "$(date "+%F %T") from step $from (last written $last) with $inp, $SLURM_NTASKS ranks" >> commit_at_start.txt
    rc=0
    mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i $inp -o UMB.out || rc=$?
    echo "$(date "+%F %T") cp2k exit $rc, last step $(laststep)" >> commit_at_start.txt
    (( $(laststep) > last )) || {{ echo "no progress from step $last"; exit 1; }}
done
"""

CHAIN = """if [[ ! -f COORD.xyz ]]; then
    src=../{nb}/UMB-pos-1.xyz
    [[ -s $src ]] || {{ echo "missing $src"; exit 1; }}
    tail -n {natoms} "$src" | awk '{{print $1, $2, $3, $4}}' > COORD.xyz
    echo "COORD.xyz = last frame of $src" >> commit_at_start.txt
fi
"""


def chain_of(wdir, meta):
    """The CHAIN block of a chain window, with the neighbour and atom count of its submit.sh."""
    if "start_from" not in meta:
        return ""
    with open(os.path.join(wdir, "submit.sh")) as fh:
        old = fh.read()
    nb = re.search(r"src=\.\./(w[-+]\d\.\d\d)/UMB-pos-1\.xyz", old)
    natoms = re.search(r'tail -n (\d+) "\$src"', old)
    if not (nb and natoms) or nb.group(1) != meta["start_from"]:
        sys.exit("%s: chain block of submit.sh does not match window.json" % wdir)
    return CHAIN.format(nb=nb.group(1), natoms=natoms.group(1))


def main(argv=None):
    dirs = sys.argv[1:] if argv is None else argv
    if not dirs:
        sys.exit(__doc__)
    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"],
                                   universal_newlines=True).strip()
    if subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"],
                               universal_newlines=True).strip():
        sys.exit("refusing: the repo tree is not clean")
    cfg = machine_config.load(machine_config.detect())
    if PARTITION not in cfg["partitions"]:
        sys.exit("partition %s not in the machine config" % PARTITION)
    module = cfg["modules"]["cp2k"]
    for wdir in dirs:
        out = os.path.join(wdir, "submit_n12.sh")
        if os.path.exists(out):
            sys.exit("%s exists: not overwritten" % out)
        with open(os.path.join(wdir, "window.json")) as fh:
            meta = json.load(fh)
        name = "%s%s" % (meta["channel"], os.path.basename(os.path.normpath(wdir)))
        script = SUBMIT_N12.format(name=name, partition=PARTITION, node=NODE, ntasks=NTASKS,
                                   head=head, module=module, chain=chain_of(wdir, meta),
                                   steps=STEPS, maxparts=MAXPARTS)
        with open(out, "w") as fh:
            fh.write(script)
        print(out, name, "chain from " + meta["start_from"] if "start_from" in meta else "")


if __name__ == "__main__":
    main()
