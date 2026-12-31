#!/usr/bin/env python3
"""Select unlabelled frames of the legacy AIMD runs for labelling at the legacy level.

The legacy labels stop near 1.95 ps of each run (they cover about 1 ps, 1 fs apart), while the
AIMD goes to 3.0 ps. This takes the later stretch of the runs of one split (RUNS of
build_dataset.py; --split train, the default, or test: runs 5, 8 and 10): MD times --start to
--end every --every fs (default 2000, 3000, 25), from PRODUCTION-pos-1.xyz. The time comes from the
comment line. A frame that repeats a labelled or an already selected one (every coordinate
within 0.01 A) is an error.
Output (a new dir; clean tree), as select_frames.py, so that make_label_jobs.py and label_map.py
work on it: frames.xyz (comment index i = 1, 2, ...), COORD.xyz, manifest.tsv, selection.json.
Frames are ordered by run, one contiguous range per run, printed at the end: one label job per
run, because the SCF guess is extrapolated from the previous frames of a job.
Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/dataset/select_legacy_extra.py --out runs/labels/legacy-extra-v1
  python3 -I src/dataset/select_legacy_extra.py --split test --out runs/labels/legacy-extra-test-v1
"""
import argparse
import datetime
import json
import multiprocessing
import os
import socket
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dataset import RUNS, SPLITS, TIME, repeats  # noqa: E402
from check_labels import read_xyz  # noqa: E402
from export_labels import rel  # noqa: E402
from label_map import ERRORS, git_state  # noqa: E402
from select_frames import E_RE, sha256  # noqa: E402

MANIFEST = ("index", "temp_K", "run", "split", "snapshot", "time_fs", "source", "comment")


def times(start, end, every):
    n = (end - start) / every
    if every <= 0 or n < 0 or abs(n - round(n)) > 1e-9:
        raise ValueError("start %s, end %s, every %s" % (start, end, every))
    return [start + every * k for k in range(int(round(n)) + 1)]


def run_frames(args):
    """One run -> (source path, sha256, [(snapshot, time, comment, atoms)])."""
    root, temp, num, wanted = args
    d = os.path.join(root, str(temp), "set-%d" % num)
    path = os.path.join(d, "PRODUCTION-pos-1.xyz")
    labelled = [a for _, a in read_xyz(os.path.join(d, "REFTRAJ-pos-1.xyz")).values()]
    found = {}
    for k, (comment, atoms) in read_xyz(path).items():
        t = float(TIME.search(comment).group(1))
        if t in wanted:
            if t in found:
                raise ValueError("%s: time %.1f fs twice" % (path, t))
            found[t] = (k, t, comment, atoms)
    missing = [t for t in wanted if t not in found]
    if missing:
        raise ValueError("%s: no frame at %s fs" % (path, missing[:5]))
    out = []
    for t in wanted:
        if repeats(found[t][3], labelled + [f[3] for f in out]):
            raise ValueError("%s: %.1f fs repeats a labelled or selected frame" % (path, t))
        out.append(found[t])
    return path, sha256(path), out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/zinco-ml/reftraj"))
    ap.add_argument("--split", choices=SPLITS, default="train")
    ap.add_argument("--start", type=float, default=2000.0)
    ap.add_argument("--end", type=float, default=3000.0)
    ap.add_argument("--every", type=float, default=25.0)
    ap.add_argument("--procs", type=int, default=7)
    ap.add_argument("--out", required=True, help="label set dir (must not exist)")
    a = ap.parse_args(argv)
    commit, dirty = git_state()
    if dirty or os.path.exists(a.out):
        print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                else a.out + " exists"), file=sys.stderr)
        return 1
    runs = [r for r in RUNS if r[2] == a.split]
    try:
        wanted = times(a.start, a.end, a.every)
        tasks = [(a.root, t, n, wanted) for t, n, _ in runs]
        if a.procs > 1:
            with multiprocessing.Pool(a.procs) as pool:
                got = pool.map(run_frames, tasks, chunksize=1)
        else:
            got = [run_frames(t) for t in tasks]
        if len({tuple(x[0] for x in f[3]) for _, _, fs in got for f in fs}) != 1:
            raise ValueError("element order differs between frames")
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    os.makedirs(a.out)
    k, inputs = 0, {}
    with open(os.path.join(a.out, "frames.xyz"), "w") as fx, \
            open(os.path.join(a.out, "manifest.tsv"), "w") as fm:
        fm.write("\t".join(MANIFEST) + "\n")
        for (temp, num, split), (path, sha, frames) in zip(runs, got):
            inputs[rel(path)] = sha
            first = k + 1
            for snap, t, comment, atoms in frames:
                k += 1
                lines = ["%3s %20.10f %20.10f %20.10f\n" % x for x in atoms]
                fx.write("%8d\n i = %8d, time = %12.3f, E = %s\n" % (
                    len(atoms), k, 0.5 * k, E_RE.search(comment).group(1)))
                fx.writelines(lines)
                if k == 1:
                    with open(os.path.join(a.out, "COORD.xyz"), "w") as fc:
                        fc.writelines(lines)
                fm.write("\t".join(str(v) for v in (
                    k, temp, "set-%d" % num, split, snap, "%.1f" % t, rel(path),
                    comment.strip())) + "\n")
            print("%d K set-%d: frames %d-%d, %.1f-%.1f fs"
                  % (temp, num, first, k, frames[0][1], frames[-1][1]))
    info = {"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
            "commit": commit, "date": datetime.datetime.now().isoformat(timespec="seconds"),
            "host": socket.gethostname(), "nframes": k, "times_fs": wanted, "inputs": inputs,
            "files": {f: sha256(os.path.join(a.out, f))
                      for f in ("COORD.xyz", "frames.xyz", "manifest.tsv")}}
    with open(os.path.join(a.out, "selection.json"), "w") as fh:
        json.dump(info, fh, indent=1)
        fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
