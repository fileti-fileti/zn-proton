#!/usr/bin/env python3
"""Make one CP2K REFTRAJ label job: frames a..b of a trajectory, labelled with the legacy
label input (docs/dataset-umbrella-labels.md; owner, 2026-12-09: same level as the legacy
labels).

The input is the legacy ~/zinco-ml/reftraj/300/set-1/REFTRAJ.inp (identical in all ten
sets) with five lines changed: TRAJ_FILE_NAME, FIRST_SNAPSHOT, LAST_SNAPSHOT, STRIDE and
STEPS (= number of frames, as in the legacy input). Basis, potential and D3 files come
from the CP2K module's data dir, as in the legacy runs (the local BASIS_MOLOPT copies of
sets 1-5 are identical to the module's, md5 4dbe2f2a..., checked 2026-12-09).

Hosts (owner's layouts, as the umbrella windows, src/umbrella/):
  n12  EPYC_9734, 112 ranks x 1 thread (several jobs share the node).
  amd  batch n09-n11, whole node, one rank per physical core (64 on n09/n10, 48 on n11);
       n09 kills CP2K after ~11-13 h (owner-reported): keep amd jobs well below 10 h.

Standard library only (Python >= 3.6). From the repo root, on a clean tree:
  python3 -I src/dataset/make_label_jobs.py --traj runs/labels/umbrella-v1/frames.xyz \
      --first 1 --last 20 --host n12 --out runs/labels/umbrella-v1/jobs/f0001-0020
"""
import argparse
import datetime
import json
import os
import re
import socket
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine_config  # noqa: E402
from select_frames import sha256  # noqa: E402

TEMPLATE = os.path.expanduser("~/zinco-ml/reftraj/300/set-1/REFTRAJ.inp")
N12 = {"partition": "EPYC_9734", "node": "n12", "ntasks": 112}       # owner, 2026-12-01
AMD = {"partition": "batch", "exclude": "n[01-06],n08", "ntasks": 96}  # owner, 2026-12-02

HEAD_N12 = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition={partition}
#SBATCH --nodes=1
#SBATCH --nodelist={node}
#SBATCH --ntasks={ntasks}
#SBATCH --cpus-per-task=1
#SBATCH --time=7-00:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
"""
HEAD_AMD = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition={partition}
#SBATCH --nodes=1
{nodeline}#SBATCH --exclusive
#SBATCH --ntasks={ntasks}
#SBATCH --cpus-per-task=1
#SBATCH --mem=0
#SBATCH --time=7-00:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
"""
BODY = """set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit {commit}" >> commit_at_start.txt
[[ ! -e REFTRAJ.out ]] || {{ echo "REFTRAJ.out exists: not starting again"; exit 1; }}
module purge
module load {module}
{run}
echo "$(date "+%F %T") cp2k exit $rc, frames labelled $(grep -vc '^ *#' REFTRAJ-1.ener || true) of {nframes}" >> commit_at_start.txt
exit $rc
"""
RUN_N12 = """export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-1}
rc=0
mpirun --mca opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp -i REFTRAJ.inp -o REFTRAJ.out || rc=$?"""
RUN_AMD = """export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 STACKSIZE=1G LIBXSMM_DEFAULT_QUANTIZATION=1
nc=$(( $(nproc --all) / 2 ))
sib=$(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list)
[[ $sib == "0,$nc" ]] || { echo "cpu0 siblings $sib, $nc cores: check the pinning"; exit 1; }
rc=0
taskset -c 0-$((nc - 1)) mpirun -np $nc --bind-to none --mca opal_set_max_sys_limits 1 \\
    --mca btl ^openib cp2k.psmp -i REFTRAJ.inp -o REFTRAJ.out || rc=$?"""

KEYS = ("TRAJ_FILE_NAME", "FIRST_SNAPSHOT", "LAST_SNAPSHOT", "STRIDE", "STEPS")


def make_input(template_text, traj, first, last, stride):
    """Legacy input with the five REFTRAJ/MD lines replaced; each must occur once."""
    nframes = (last - first) // stride + 1
    new = {"TRAJ_FILE_NAME": traj, "FIRST_SNAPSHOT": first, "LAST_SNAPSHOT": last,
           "STRIDE": stride, "STEPS": nframes}
    out = template_text
    for k in KEYS:
        pat = re.compile(r"^(\s*%s)\s+\S+\s*$" % k, re.M)
        if len(pat.findall(out)) != 1:
            raise ValueError("%s must occur once in the template" % k)
        out = pat.sub(lambda m: "%s %s" % (m.group(1), new[k]), out)
    return out, nframes


def frame_atoms(traj, index):
    """Atom lines (element x y z) of the index-th frame (1-based position) of an xyz file."""
    with open(traj) as fh:
        k = 0
        while True:
            head = fh.readline()
            if not head.strip():
                raise ValueError("%s has fewer than %d frames" % (traj, index))
            n = int(head)
            fh.readline()
            k += 1
            atoms = [fh.readline() for _ in range(n)]
            if k == index:
                return ["%s %s %s %s" % tuple(a.split()[:4]) for a in atoms]


def count_frames(traj):
    n = 0
    with open(traj) as fh:
        for line in fh:
            if re.match(r"^\s*\d+\s*$", line):
                n += 1
                nat = int(line)
                for _ in range(nat + 1):
                    next(fh)
    return n


def submit_script(host, name, nodelist, commit, module, nframes):
    if host == "n12":
        head = HEAD_N12.format(name=name, node=nodelist or N12["node"], **{
            k: N12[k] for k in ("partition", "ntasks")})
        run = RUN_N12
    else:
        nodeline = ("#SBATCH --nodelist=%s\n" % nodelist if nodelist
                    else "#SBATCH --exclude=%s\n" % AMD["exclude"])
        head = HEAD_AMD.format(name=name, nodeline=nodeline, partition=AMD["partition"],
                               ntasks=AMD["ntasks"])
        run = RUN_AMD
    return head + BODY.format(commit=commit, module=module, run=run, nframes=nframes)


def git_state():
    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"],
                                   universal_newlines=True).strip()
    dirty = subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"],
                                    universal_newlines=True).strip()
    return head, bool(dirty)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--traj", required=True, help="xyz trajectory (frames to label)")
    ap.add_argument("--first", type=int, required=True, help="first frame, 1-based")
    ap.add_argument("--last", type=int, required=True, help="last frame, 1-based")
    ap.add_argument("--stride", type=int, default=1)
    ap.add_argument("--host", choices=("n12", "amd"), required=True)
    ap.add_argument("--nodelist", help="pin the job to a node (tests: n10, n11)")
    ap.add_argument("--name", help="Slurm job name (default: lab<first>-<last>)")
    ap.add_argument("--out", required=True, help="job dir (must not exist)")
    ap.add_argument("--template", default=TEMPLATE)
    a = ap.parse_args(argv)
    commit, dirty = git_state()
    if dirty:
        print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
        return 1
    if os.path.exists(a.out):
        print("refusing: %s exists" % a.out, file=sys.stderr)
        return 1
    if not 1 <= a.first <= a.last or a.stride < 1:
        print("refusing: need 1 <= first <= last and stride >= 1", file=sys.stderr)
        return 1
    traj = os.path.abspath(a.traj)
    total = count_frames(traj)
    if a.last > total:
        print("refusing: %s has %d frames, last = %d" % (traj, total, a.last), file=sys.stderr)
        return 1
    cfg = machine_config.load(machine_config.detect())
    module = cfg["modules"]["cp2k"]
    with open(a.template) as fh:
        text, nframes = make_input(fh.read(), traj, a.first, a.last, a.stride)
    name = a.name or "lab%d-%d" % (a.first, a.last)
    os.makedirs(a.out)
    with open(os.path.join(a.out, "REFTRAJ.inp"), "w") as fh:
        fh.write(text)
    with open(os.path.join(a.out, "COORD.xyz"), "w") as fh:
        fh.write("\n".join(frame_atoms(traj, a.first)) + "\n")
    with open(os.path.join(a.out, "submit.sh"), "w") as fh:
        fh.write(submit_script(a.host, name, a.nodelist, commit, module, nframes))
    info = {"argv": [os.path.relpath(__file__, REPO)] + (argv or sys.argv[1:]),
            "commit": commit, "date": datetime.datetime.now().isoformat(timespec="seconds"),
            "host_made": socket.gethostname(), "host": a.host, "nodelist": a.nodelist,
            "traj": traj, "traj_sha256": sha256(traj), "traj_frames": total,
            "first": a.first, "last": a.last, "stride": a.stride, "nframes": nframes,
            "template": os.path.abspath(a.template), "template_sha256": sha256(a.template),
            "module": module}
    with open(os.path.join(a.out, "job.json"), "w") as fh:
        json.dump(info, fh, indent=1)
        fh.write("\n")
    print("%s: frames %d-%d (stride %d, %d frames), host %s%s"
          % (a.out, a.first, a.last, a.stride, nframes, a.host,
             " on " + a.nodelist if a.nodelist else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
