#!/usr/bin/env python3
"""Build the training dataset: legacy labels + one label export (docs/dataset-umbrella-labels.md,
Output, Merge; ADR-0102).

Legacy labels: <root>/<T>/set-<n>/ (~/zinco-ml/reftraj, read-only), files REFTRAJ.inp,
REFTRAJ.out, REFTRAJ-1.ener, REFTRAJ-frc-1.xyz, REFTRAJ-pos-1.xyz, PRODUCTION-pos-1.xyz. Split
by whole runs, as the legacy data/<T>K/{treino_val,teste}: train sets 1-4, 6-7, 9; test sets
5, 8, 10 (RUNS below).
Per temperature, the frames asked (--train, --test: 300, 400, 500 K) are shared equally among
its runs (the first runs take the remainder). The MD time of label k is that of AIMD snapshot
FIRST_SNAPSHOT + STRIDE (k - 1) in PRODUCTION-pos-1.xyz (the label files of some runs carry time 0).
In each run: a frame that repeats an earlier labelled one (no coordinate differs by more than
0.01 A) is dropped: some AIMD runs relived a stretch after a restart, with new times in the
comments. Then the picks are evenly spaced, first and last included.

Checks (any failure: nothing is written, exit 1):
  - legacy: every labelled geometry = its AIMD snapshot (elements; |dx| <= 1e-6 A); positions, forces and .ener rows of a run are equal in number; for each picked frame
    the energies of the position comment, .ener and REFTRAJ.out agree within 1e-8 Ha and the
    force block has the frame's elements; no "SCF run NOT converged"; &CELL as export_labels.py;
  - export dir (export_labels.py --out): sha256sums.txt holds; its keys and constants are the
    ones used here;
  - one cell and one element order in the whole dataset; no frame twice (positions).

Output with --out (a new dir; clean tree; commit recorded): train.xyz, test.xyz (legacy frames,
then the export's lines unchanged), manifest.tsv, dataset.json, sha256sums.txt. Format, units and
constants as export_labels.py; legacy frames carry config_type legacy_<T>K, run and time_fs.
train.xyz holds no validation split: the training protocol makes it (from run, time_fs, window).
Without --out: the checks and the report only.
Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/dataset/build_dataset.py --export runs/labels/export-v1 --out runs/dataset/v1
"""
import argparse
import datetime
import hashlib
import json
import multiprocessing
import os
import re
import socket
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_labels import DX_MAX, QS, read_ener, read_forces, read_xyz  # noqa: E402
from export_labels import (DE_MAX, HARTREE_BOHR_EV_A, HARTREE_EV, read_cell, rel)  # noqa: E402
from label_map import ERRORS, git_state  # noqa: E402
from select_frames import sha256  # noqa: E402

RUNS = ((300, 1, "train"), (300, 2, "train"), (300, 3, "train"), (300, 4, "train"),
        (300, 5, "test"), (400, 6, "train"), (400, 7, "train"), (400, 8, "test"),
        (500, 9, "train"), (500, 10, "test"))
TEMPS = (300, 400, 500)
SPLITS = ("train", "test")
FILES = ("REFTRAJ.inp", "REFTRAJ.out", "REFTRAJ-1.ener", "REFTRAJ-frc-1.xyz",
         "REFTRAJ-pos-1.xyz", "PRODUCTION-pos-1.xyz")
DUP_DX = 0.01  # A; within 1 fs, the label spacing, some H moves more than this
TIME = re.compile(r"time =\s*([\d.]+)")
ENERGY = re.compile(r"\bE =\s*(-?[\d.]+)")
MANIFEST = ("file", "position", "config_type", "source", "frame", "time_fs", "energy_eV")


def repeats(atoms, kept):
    """True if a kept frame has every coordinate within DUP_DX (checked atom by atom)."""
    return any(all(abs(a[i] - b[i]) <= DUP_DX for a, b in zip(atoms, old) for i in (1, 2, 3))
               for old in kept)


def share(total, k):
    """total frames over k runs: equal parts, the remainder to the first ones."""
    return [total // k + (1 if i < total % k else 0) for i in range(k)]


def pick(items, n):
    """n evenly spaced items, first and last included."""
    if n > len(items):
        raise ValueError("%d frames asked, %d available" % (n, len(items)))
    if n < 2:
        return items[:n]
    return [items[(2 * j * (len(items) - 1) + (n - 1)) // (2 * (n - 1))] for j in range(n)]


def load_run(args):
    """One legacy run -> (frames, info)."""
    root, temp, num, split, n = args
    d = os.path.join(root, str(temp), "set-%d" % num)
    path = {f: os.path.join(d, f) for f in FILES}
    pos = read_xyz(path["REFTRAJ-pos-1.xyz"])
    frc = read_forces(path["REFTRAJ-frc-1.xyz"])
    ener = read_ener(path["REFTRAJ-1.ener"])
    with open(path["REFTRAJ.out"]) as fh:
        out = fh.read()
    if "SCF run NOT converged" in out:
        raise ValueError("%s: SCF run NOT converged" % d)
    qs = [float(x) for x in QS.findall(out)]
    if not len(pos) == len(frc) == len(ener):
        raise ValueError("%s: positions %d, forces %d, .ener %d"
                         % (d, len(pos), len(frc), len(ener)))
    with open(path["REFTRAJ.inp"]) as fh:
        inp = fh.read()
    first, stride = (int(re.search(r"^\s*%s\s+(\d+)\s*$" % w, inp, re.M).group(1))
                     for w in ("FIRST_SNAPSHOT", "STRIDE"))
    snap = {k: first + stride * (k - 1) for k in pos}
    aimd = read_xyz(path["PRODUCTION-pos-1.xyz"], snap.values())
    kept, unique = [], []
    for k in range(1, min(len(pos), len(qs)) + 1):
        ref = aimd[snap[k]]
        if (len(ref[1]) != len(pos[k][1])
                or any(a[0] != b[0] or max(abs(a[i] - b[i]) for i in (1, 2, 3)) > DX_MAX
                       for a, b in zip(ref[1], pos[k][1]))):
            raise ValueError("%s frame %d is not AIMD snapshot %d" % (d, k, snap[k]))
        t = float(TIME.search(ref[0]).group(1))
        if not repeats(pos[k][1], kept):
            kept.append(pos[k][1])
            unique.append((k, t))
    frames = []
    for k, t in pick(unique, n):
        comment, atoms = pos[k]
        es = (float(ENERGY.search(comment).group(1)), ener[k - 1][1], qs[k - 1])
        if max(es) - min(es) > DE_MAX:
            raise ValueError("%s frame %d: energies %s" % (d, k, es))
        if [a[0] for a in atoms] != [a[0] for a in frc[k - 1]]:
            raise ValueError("%s frame %d: force block elements differ" % (d, k))
        frames.append({"temp": temp, "run": num, "split": split, "frame": k, "time": t,
                       "snapshot": snap[k],
                       "energy_ha": es[2], "atoms": atoms, "forces": frc[k - 1]})
    return frames, {"dir": rel(d), "split": split, "labelled": len(pos), "distinct": len(unique),
                    "taken": len(frames), "time_fs": [unique[0][1], unique[-1][1]],
                    "cell": read_cell(path["REFTRAJ.inp"]),
                    "sha256": {f: sha256(p) for f, p in path.items()}}


def frame_text(f, cell):
    lattice = "%s 0.0 0.0 0.0 %s 0.0 0.0 0.0 %s" % tuple(cell)
    head = ('Lattice="%s" Properties=species:S:1:pos:R:3:forces:R:3 energy=%.10f pbc="T T T" '
            'config_type=legacy_%dK label_set=legacy frame=%d split=%s run=set-%d snapshot=%d '
            'time_fs=%.1f'
            % (lattice, f["energy_ha"] * HARTREE_EV, f["temp"], f["frame"], f["split"],
               f["run"], f["snapshot"], f["time"]))
    c = HARTREE_BOHR_EV_A
    body = "".join("%-2s %16.10f %16.10f %16.10f %16.10f %16.10f %16.10f\n"
                   % (el, x, y, z, fx * c, fy * c, fz * c)
                   for (el, x, y, z), (_, fx, fy, fz) in zip(f["atoms"], f["forces"]))
    return head, body


def split_frames(path):
    """extxyz -> iterator of (comment, body text, elements, positions key)."""
    with open(path) as fh:
        while True:
            head = fh.readline()
            if not head.strip():
                return
            comment = fh.readline().rstrip("\n")
            lines = [fh.readline() for _ in range(int(head))]
            if not lines[-1].endswith("\n"):
                raise ValueError("%s: truncated" % path)
            yield (comment, "".join(lines)) + geometry(lines)


def geometry(lines):
    rows = [l.split() for l in lines]
    key = hashlib.sha256(" ".join("%.6f" % float(x) for r in rows for x in r[1:4]).encode())
    return tuple(r[0] for r in rows), key.hexdigest()


def field(comment, key):
    m = re.search(r'(?:^| )%s=("[^"]*"|\S+)' % re.escape(key), comment)
    if not m:
        raise ValueError("no %s in %r" % (key, comment[:80]))
    return m.group(1).strip('"')


def check_export(d):
    """sha256sums.txt, keys and constants of an export dir. -> its export.json dict."""
    with open(os.path.join(d, "sha256sums.txt")) as fh:
        sums = dict(reversed(l.split()) for l in fh if l.strip())
    for f in ("train.xyz", "test.xyz", "export.json"):
        if sums.get(f) != sha256(os.path.join(d, f)):
            raise ValueError("%s: %s does not match sha256sums.txt" % (d, f))
    with open(os.path.join(d, "export.json")) as fh:
        info = json.load(fh)
    if info["keys"] != {"energy": "energy", "forces": "forces"}:
        raise ValueError("%s: keys %s" % (d, info["keys"]))
    c = info["constants"]
    if (c["hartree_eV"], c["hartree_per_bohr_eV_per_A"]) != (HARTREE_EV, HARTREE_BOHR_EV_A):
        raise ValueError("%s: constants %s" % (d, c))
    return info


def build(root, export, asked, procs=5):
    """-> ({split: [(comment, body, manifest row)]}, info)."""
    tasks = []
    for temp in TEMPS:
        for split in SPLITS:
            runs = [r for r in RUNS if r[0] == temp and r[2] == split]
            for r, n in zip(runs, share(asked[split][TEMPS.index(temp)], len(runs))):
                tasks.append((root, temp, r[1], split, n))
    if procs > 1:
        with multiprocessing.Pool(procs) as pool:
            runs = pool.map(load_run, tasks, chunksize=1)
    else:
        runs = [load_run(t) for t in tasks]
    exp = check_export(export)
    cells = {tuple(float(x) for x in i["cell"]) for _, i in runs}
    cells.add(tuple(float(x) for x in exp["cell_A"]))
    if len(cells) != 1:
        raise ValueError("cells differ: %s" % sorted(cells))
    data, seen, orders = {s: [] for s in SPLITS}, {}, set()

    def add(split, comment, body, elements, key, source, frame, time):
        if key in seen:
            raise ValueError("same positions: %s frame %s and %s" % (source, frame, seen[key]))
        seen[key] = "%s frame %s" % (source, frame)
        orders.add(elements)
        data[split].append((comment, body, (field(comment, "config_type"), source, frame, time,
                                            field(comment, "energy"))))

    for frames, info in runs:
        for f in frames:
            comment, body = frame_text(f, exp["cell_A"])
            add(f["split"], comment, body, *geometry(body.splitlines()),
                source="set-%d" % f["run"], frame=f["frame"], time="%.1f" % f["time"])
    for split in SPLITS:
        for comment, body, elements, key in split_frames(os.path.join(export, split + ".xyz")):
            if field(comment, "split") != split:
                raise ValueError("%s.xyz: a frame says split=%s" % (split, field(comment, "split")))
            if field(comment, "config_type").startswith("legacy_"):  # select_legacy_extra.py
                source = "%s/%s" % (field(comment, "label_set"), field(comment, "run"))
                time = field(comment, "time_fs")
            else:
                source = field(comment, "window")
                time = "%.1f" % (0.5 * int(field(comment, "step")))
            add(split, comment, body, elements, key, source=source,
                frame=field(comment, "frame"), time=time)
    if len(orders) != 1:
        raise ValueError("%d element orders" % len(orders))
    counts = {}
    for split in SPLITS:
        for _, _, row in data[split]:
            c = counts.setdefault(split, {})
            c[row[0]] = c.get(row[0], 0) + 1
    return data, {"runs": [i for _, i in runs], "counts": counts, "cell_A": exp["cell_A"],
                  "n_atoms": len(next(iter(orders))),
                  "export": {"dir": rel(export), "commit": exp["commit"], "sha256": {
                      f: sha256(os.path.join(export, f)) for f in ("train.xyz", "test.xyz")}}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/zinco-ml/reftraj"))
    ap.add_argument("--export", required=True, help="export_labels.py output dir")
    ap.add_argument("--train", type=int, nargs=3, default=(1300, 1000, 500),
                    help="legacy training frames at 300 400 500 K (default: the SI's)")
    ap.add_argument("--test", type=int, nargs=3, default=(200, 200, 200))
    ap.add_argument("--out", help="write the dataset here (a new dir; needs a clean tree)")
    a = ap.parse_args(argv)
    commit = None
    if a.out:
        commit, dirty = git_state()
        if dirty or os.path.exists(a.out):
            print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                    else a.out + " exists"), file=sys.stderr)
            return 1
    try:
        data, info = build(a.root, a.export, {"train": a.train, "test": a.test})
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    for r in info["runs"]:
        print("%-5s %s: labelled %d, distinct %d (%.1f-%.1f fs), taken %d"
              % (r["split"], r["dir"], r["labelled"], r["distinct"], r["time_fs"][0],
                 r["time_fs"][1], r["taken"]))
    for split in SPLITS:
        print("%s %d: %s" % (split, len(data[split]), ", ".join(
            "%s %d" % kv for kv in sorted(info["counts"][split].items()))))
    if not a.out:
        return 0
    os.makedirs(a.out)
    with open(os.path.join(a.out, "manifest.tsv"), "w") as man:
        man.write("\t".join(MANIFEST) + "\n")
        for split in SPLITS:
            with open(os.path.join(a.out, split + ".xyz"), "w") as fh:
                for k, (comment, body, row) in enumerate(data[split], start=1):
                    fh.write("%d\n%s\n%s" % (info["n_atoms"], comment, body))
                    man.write("\t".join(str(v) for v in (split + ".xyz", k) + row) + "\n")
    files = {f: sha256(os.path.join(a.out, f)) for f in sorted(os.listdir(a.out))}
    info.update({"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
                 "commit": commit, "host": socket.gethostname(),
                 "date": datetime.datetime.now().isoformat(timespec="seconds"),
                 "keys": {"energy": "energy", "forces": "forces"},
                 "constants": {"hartree_eV": HARTREE_EV,
                               "hartree_per_bohr_eV_per_A": HARTREE_BOHR_EV_A}, "files": files})
    with open(os.path.join(a.out, "dataset.json"), "w") as fh:
        json.dump(info, fh, indent=1, sort_keys=True)
        fh.write("\n")
    files["dataset.json"] = sha256(os.path.join(a.out, "dataset.json"))
    with open(os.path.join(a.out, "sha256sums.txt"), "w") as fh:
        fh.writelines("%s  %s\n" % (files[f], f) for f in sorted(files))
    print("wrote %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
