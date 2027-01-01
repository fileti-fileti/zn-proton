#!/usr/bin/env python3
"""Make one GPU job dir of the training protocol (docs/training-protocol.md, How to run), SDumont.

  eval   the unchanged foundation model on valid.xyz and train.xyz -> pred_valid.xyz and
         pred_train.xyz, the input of shift_e0s.py;
  train  one MACE training: configs/train/<version>.yaml plus name, seed, paths and E0s. With
         --epochs 1 it is the timing job: the seed job itself, stopped after one epoch.
Checks (any failure: nothing is written, exit 1): clean tree; a new --out; the split and the
foundation model match their sha256sums.txt; for train, the E0s were made from these same files.
Nothing is submitted. The job refuses to start twice in the same dir, and it does not restart by
itself: MACE restarts from the best checkpoint, not the last, and forgets its best loss.

Slurm layout and environment as in the owner's dmim-proton trainings (2026-12-31): 1 V100,
12 CPUs, expandable_segments (without it a V100 ran out of memory there), sdumont8042 excluded.
Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/train/make_train_job.py eval --time 1:00:00 --out runs/train/v1/foundation-eval
  python3 -I src/train/make_train_job.py train --seed 1 --epochs 1 --time 1:00:00 \\
      --out runs/train/v1/timing
  python3 -I src/train/make_train_job.py train --seed 1 --time <from timing> \\
      --out runs/train/v1/seed-1
"""
import argparse
import datetime
import json
import os
import re
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "dataset"), os.path.join(REPO, "scripts")]
import machine_config  # noqa: E402
from export_labels import rel  # noqa: E402
from label_map import ERRORS, git_state  # noqa: E402
from split_train import check_sum  # noqa: E402

SCRIPT = """#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition={partition}
#SBATCH --exclude=sdumont8042
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=12
#SBATCH --time={time}
#SBATCH --output=slurm-%j.out
#SBATCH --error=slurm-%j.err
set -eo pipefail
cd {run}
[[ ! -e commit_at_start.txt ]] || {{ echo "already started once: not starting again"; exit 1; }}
echo "$(date "+%F %T") job $SLURM_JOB_ID on $(hostname), generated at commit {commit}" >> commit_at_start.txt
source {conda_sh}
conda activate {env}
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader -l 30 > gpu_usage.log &
mon=$!
rc=0
{command} || rc=$?
kill $mon || true
echo "$(date "+%F %T") exit $rc" >> commit_at_start.txt
exit $rc
"""
EVAL = ("mace_eval_configs --configs {split}/{part}.xyz --model {foundation} "
        "--output pred_{part}.xyz --device cuda --default_dtype float64 --batch_size 2")


def config(text, add, epochs=None):
    """The fixed options (text) plus add; epochs replaces max_num_epochs."""
    if epochs:
        text, n = re.subn(r"(?m)^max_num_epochs: \d+$", "max_num_epochs: %d" % epochs, text)
        if n != 1:
            raise ValueError("max_num_epochs must occur once in the config")
    twice = [k for k in add if re.search(r"(?m)^%s:" % k, text)]
    if twice:
        raise ValueError("already in the config: %s" % ", ".join(twice))
    return text + "".join("%s: %s\n" % (k, json.dumps(v)) for k, v in add.items())


def main(argv=None, machine=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("kind", choices=("eval", "train"))
    ap.add_argument("--seed", type=int, help="train only; 1, 2 or 3 in the protocol")
    ap.add_argument("--epochs", type=int, help="train only; timing job: 1")
    ap.add_argument("--time", required=True, help="Slurm wall time")
    ap.add_argument("--out", required=True, help="job dir (must not exist)")
    ap.add_argument("--version", default="v1", help="configs/train/<version>.yaml")
    ap.add_argument("--split", default="runs/train/v1/data", help="split_train.py output")
    ap.add_argument("--e0s", default="runs/train/v1/e0s", help="shift_e0s.py output")
    ap.add_argument("--foundation", default="data/foundation/mace-omat-0-small.model")
    ap.add_argument("--partition", default="sequana_gpu")
    a = ap.parse_args(argv)
    if (a.kind == "train") != (a.seed is not None) or (a.kind == "eval" and a.epochs):
        ap.error("train needs --seed; eval takes neither --seed nor --epochs")
    commit, dirty = git_state()
    if dirty or os.path.exists(a.out):
        print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                else a.out + " exists"), file=sys.stderr)
        return 1
    try:
        cfg = machine or machine_config.load(machine_config.detect())
        conda_sh, env = cfg["python"]["conda_sh"], cfg["python"]["envs"][0]
        if cfg["name"] != "sdumont" or a.partition not in cfg["partitions"] \
                or "unknown" in (conda_sh, env):
            raise ValueError("needs sdumont, one of its partitions, and conda_sh in its YAML")
        sums = {os.path.join(a.split, f): check_sum(a.split, f) for f in ("train.xyz", "valid.xyz")}
        sums[a.foundation] = check_sum(*os.path.split(a.foundation))
        split, foundation = os.path.realpath(a.split), os.path.realpath(a.foundation)
        files = {}
        if a.kind == "eval":
            name = "zn-foundation-eval"
            command = " \\\n  && ".join(EVAL.format(split=split, part=p, foundation=foundation)
                                        for p in ("valid", "train"))
        else:
            with open(os.path.join(a.e0s, "shift.json")) as fh:
                made_from = set(json.load(fh)["sha256"].values())
            if not set(sums.values()) <= made_from:
                raise ValueError("%s was not made from this split and foundation model" % a.e0s)
            name = "zn-%s-%s" % (a.version, "timing" if a.epochs else "seed%d" % a.seed)
            with open(os.path.join(REPO, "configs", "train", a.version + ".yaml")) as fh:
                files["config.yaml"] = config(fh.read(), {
                    "name": name, "seed": a.seed, "foundation_model": foundation,
                    "train_file": os.path.join(split, "train.xyz"),
                    "valid_file": os.path.join(split, "valid.xyz"),
                    "E0s": os.path.join(os.path.realpath(a.e0s), "E0s.json")}, a.epochs)
            command = "mace_run_train --config config.yaml"
    except ERRORS + (machine_config.ConfigError,) as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    files["submit.sh"] = SCRIPT.format(name=name, partition=a.partition, time=a.time, commit=commit,
                                       run=os.path.realpath(a.out), conda_sh=conda_sh, env=env,
                                       command=command)
    files["job.json"] = json.dumps(
        {"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
         "commit": commit, "date": datetime.datetime.now().isoformat(timespec="seconds"),
         "host_made": socket.gethostname(), "env": env,
         "sha256": {rel(p): s for p, s in sums.items()}}, indent=1, sort_keys=True) + "\n"
    os.makedirs(a.out)
    for f, text in files.items():
        with open(os.path.join(a.out, f), "w") as fh:
            fh.write(text)
    print("wrote %s (not submitted): %s, %s, %s" % (a.out, name, a.partition, a.time))
    return 0


if __name__ == "__main__":
    sys.exit(main())
