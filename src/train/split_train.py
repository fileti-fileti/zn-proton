#!/usr/bin/env python3
"""Validation split of the training frames, by time (docs/training-protocol.md, Validation split).

Input: a dataset dir (build_dataset.py --out); only its train.xyz is read, and it must match
sha256sums.txt. Each frame goes to one part, by time_fs (legacy) or step (umbrella):
  legacy_<T>K         valid: t >= 2800 fs;    train: t <= 2750 fs;    between: dropped
  umbrella_<channel>  valid: step >= 1400;    train: step <= 1300;    between: dropped
i.e. a gap of 50 fs (100 steps of 0.5 fs) between training and validation.
Checks (any failure: nothing is written, exit 1): every frame says split=train; its config_type
is one of the two kinds; the counts are those of the protocol (EXPECT).

Output with --out (a new dir; clean tree; commit recorded): train.xyz and valid.xyz (the input
frames, unchanged, in order), split.json, sha256sums.txt. Without --out: the checks and the
report only.
Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/train/split_train.py runs/dataset/v2 --out runs/train/v1/data
"""
import argparse
import datetime
import json
import os
import socket
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "dataset"))
from build_dataset import field  # noqa: E402
from export_labels import rel  # noqa: E402
from label_map import ERRORS, git_state  # noqa: E402
from select_frames import sha256  # noqa: E402

# config_type prefix: (time field, last training value, first validation value)
CUTS = {"legacy_": ("time_fs", 2750.0, 2800.0), "umbrella_": ("step", 1300.0, 1400.0)}
PARTS = ("train", "valid", "dropped")
EXPECT = {"train": 3737, "valid": 198, "dropped": 52}  # protocol, 2026-12-31


def blocks(path):
    """extxyz -> iterator of (comment, atom lines), lines unchanged."""
    with open(path) as fh:
        while True:
            head = fh.readline()
            if not head.strip():
                return
            comment = fh.readline().rstrip("\n")
            lines = [fh.readline() for _ in range(int(head))]
            if not lines[-1].endswith("\n"):
                raise ValueError("%s: truncated" % path)
            yield comment, lines


def part(comment):
    """Comment line of a frame -> train, valid or dropped."""
    if field(comment, "split") != "train":
        raise ValueError("a frame says split=%s: not training data" % field(comment, "split"))
    config = field(comment, "config_type")
    for prefix, (key, last_train, first_valid) in CUTS.items():
        if config.startswith(prefix):
            t = float(field(comment, key))
            return "valid" if t >= first_valid else "train" if t <= last_train else "dropped"
    raise ValueError("config_type %s has no cut" % config)


def check_sum(d, name):
    """sha256 of d/name, which must be the one in d/sha256sums.txt."""
    with open(os.path.join(d, "sha256sums.txt")) as fh:
        sums = dict(reversed(l.split()) for l in fh if l.strip())
    sha = sha256(os.path.join(d, name))
    if sums.get(name) != sha:
        raise ValueError("%s: %s does not match sha256sums.txt" % (d, name))
    return sha


def main(argv=None, expect=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dataset", help="dataset dir, e.g. runs/dataset/v2")
    ap.add_argument("--out", help="write the split here (a new dir; needs a clean tree)")
    a = ap.parse_args(argv)
    expect = EXPECT if expect is None else expect
    commit = None
    if a.out:
        commit, dirty = git_state()
        if dirty or os.path.exists(a.out):
            print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                    else a.out + " exists"), file=sys.stderr)
            return 1
    src = os.path.join(a.dataset, "train.xyz")
    counts = {p: {} for p in PARTS}
    try:
        sha = check_sum(a.dataset, "train.xyz")
        where = []
        for comment, _ in blocks(src):
            where.append(part(comment))
            c, config = counts[where[-1]], field(comment, "config_type")
            c[config] = c.get(config, 0) + 1
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    total = {p: sum(counts[p].values()) for p in PARTS}
    for p in PARTS:
        print("%-7s %4d: %s" % (p, total[p], ", ".join("%s %d" % kv
                                                       for kv in sorted(counts[p].items()))))
    if total != expect:
        print("FAIL counts: the protocol says %s" % expect)
        return 1
    if not a.out:
        return 0
    os.makedirs(a.out)
    out = {p: open(os.path.join(a.out, p + ".xyz"), "w") for p in ("train", "valid")}
    for p, (comment, lines) in zip(where, blocks(src)):
        if p in out:
            out[p].write("%d\n%s\n%s" % (len(lines), comment, "".join(lines)))
    for fh in out.values():
        fh.close()
    files = {p + ".xyz": sha256(os.path.join(a.out, p + ".xyz")) for p in out}
    with open(os.path.join(a.out, "split.json"), "w") as fh:
        json.dump({"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
                   "commit": commit, "host": socket.gethostname(),
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "source": {"file": rel(src), "sha256": sha}, "cuts": CUTS, "counts": counts,
                   "files": files}, fh, indent=1, sort_keys=True)
        fh.write("\n")
    files["split.json"] = sha256(os.path.join(a.out, "split.json"))
    with open(os.path.join(a.out, "sha256sums.txt"), "w") as fh:
        fh.writelines("%s  %s\n" % (files[f], f) for f in sorted(files))
    print("wrote %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
