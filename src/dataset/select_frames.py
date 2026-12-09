#!/usr/bin/env python3
"""Select umbrella-window frames for labelling at the legacy label level
(docs/dataset-umbrella-labels.md; owner, 2026-12-09).

Per complete window: the frames at the given steps (default rule: 550, 600, ..., 1500,
i.e. every 25 fs after 250 fs), taken from the window's merged trajectory: part1/,
part2/, ..., then the window dir; a step written twice keeps its later copy (as in
analysis/phase0/umbrella_check.py). Windows whose δ0 is in --test-delta0 go to the test
split. Frames are written in the order channel, δ0, step to <out>/frames.xyz, with the
comment line rewritten to a sequential index (i = 1, 2, ...; CP2K REFTRAJ counts
FIRST_SNAPSHOT from 1 in the file and reads the step from the comment line), so a label
job takes frames a..b with FIRST_SNAPSHOT a, LAST_SNAPSHOT b. Also written:
<out>/COORD.xyz (first frame, CP2K &COORD format), <out>/manifest.tsv (one row per frame:
index, channel, δ0, split, source step and file) and <out>/selection.json (arguments,
commit, sha256 of the inputs and outputs).

Standard library only (Python >= 3.6). From the repo root, on a clean tree:
  python3 -I src/dataset/select_frames.py --out runs/labels/umbrella-v1 \
      --test-delta0 -0.4 0.4 <window dir> [<window dir> ...]
"""
import argparse
import datetime
import hashlib
import itertools
import json
import os
import re
import socket
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STEP_RE = re.compile(r"\bi\s*=\s*(\d+)")
E_RE = re.compile(r"\bE\s*=\s*(-?\d+\.?\d*(?:[eE][-+]?\d+)?)")
POS = "UMB-pos-1.xyz"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sources(wdir):
    """part1/, part2/, ... (numeric order), then the window dir itself."""
    parts = [d for d in os.listdir(wdir) if re.match(r"^part\d+$", d)
             and os.path.isdir(os.path.join(wdir, d))]
    parts.sort(key=lambda d: int(d[4:]))
    return [os.path.join(wdir, d) for d in parts] + [wdir]


def read_frames(path, wanted):
    """-> ({step: (comment, [atom lines])} for the wanted steps, all steps seen)."""
    found, seen = {}, set()
    with open(path) as fh:
        while True:
            head = fh.readline()
            if not head.strip():
                break
            n = int(head)
            comment = fh.readline().rstrip("\n")
            m = STEP_RE.search(comment)
            if not m:
                raise ValueError("%s: no step in comment line %r" % (path, comment))
            step = int(m.group(1))
            seen.add(step)
            if step in wanted:
                atoms = [fh.readline().rstrip("\n") for _ in range(n)]
                if len(atoms[-1].split()) < 4:
                    raise ValueError("%s: truncated frame at step %d" % (path, step))
                found[step] = (comment, atoms)
            else:
                for _ in itertools.islice(fh, n):
                    pass
    return found, seen


def window_frames(wdir, steps):
    """Merge the sources of one window. -> (frames {step: (comment, atoms, source)},
    max step seen, [(source file, sha256)])."""
    wanted = set(steps)
    frames, top, used = {}, -1, []
    for src in sources(wdir):
        path = os.path.join(src, POS)
        if not os.path.exists(path):
            continue
        found, seen = read_frames(path, wanted)
        for st, (c, a) in found.items():
            frames[st] = (c, a, path)          # later source wins
        if seen:
            top = max(top, max(seen))
        used.append((path, sha256(path)))
    return frames, top, used


def window_meta(wdir):
    with open(os.path.join(wdir, "window.json")) as fh:
        meta = json.load(fh)
    return meta["channel"], round(float(meta["delta0"]), 2)


def select(windows, steps, test_delta0, out, skip_incomplete=False):
    """Write frames.xyz, COORD.xyz and manifest.tsv to out. -> summary dict."""
    test = set(round(float(d), 2) for d in test_delta0)
    rows, sources_used, skipped = [], [], []
    keyed = sorted((window_meta(w) + (os.path.abspath(w),) for w in windows))
    for i in range(1, len(keyed)):
        if keyed[i][:2] == keyed[i - 1][:2]:
            raise ValueError("two windows for %s δ0 %+.2f: %s, %s"
                             % (keyed[i][0], keyed[i][1], keyed[i - 1][2], keyed[i][2]))
    symbols = None
    frames_out = []
    for channel, d0, wdir in keyed:
        frames, top, used = window_frames(wdir, steps)
        missing = [s for s in steps if s not in frames]
        if missing or top < max(steps):
            why = "%s: missing steps %s, last step %d" % (wdir, missing[:5], top)
            if skip_incomplete:
                skipped.append(why)
                continue
            raise ValueError("incomplete window " + why)
        sources_used.extend(used)
        split = "test" if d0 in test else "train"
        for st in steps:
            comment, atoms, src = frames[st]
            sym = [a.split()[0] for a in atoms]
            if symbols is None:
                symbols = sym
            elif sym != symbols:
                raise ValueError("%s step %d: atom order differs from the first frame"
                                 % (wdir, st))
            frames_out.append((comment, atoms))
            rows.append((channel, d0, split, st, wdir, src, comment))
    if not rows:
        raise ValueError("no complete window")
    os.makedirs(out)
    with open(os.path.join(out, "frames.xyz"), "w") as fh:
        for k, (comment, atoms) in enumerate(frames_out, 1):
            m = E_RE.search(comment)
            e = float(m.group(1)) if m else 0.0
            fh.write("%8d\n i = %8d, time = %12.3f, E = %20.10f\n"
                     % (len(atoms), k, 0.5 * k, e))
            fh.write("\n".join(atoms) + "\n")
    with open(os.path.join(out, "COORD.xyz"), "w") as fh:
        for a in frames_out[0][1]:
            p = a.split()
            fh.write("%s %s %s %s\n" % tuple(p[:4]))
    with open(os.path.join(out, "manifest.tsv"), "w") as fh:
        fh.write("index\tchannel\tdelta0\tsplit\tstep\ttime_fs\twindow\tsource\tcomment\n")
        for k, (ch, d0, split, st, wdir, src, comment) in enumerate(rows, 1):
            fh.write("%d\t%s\t%+.2f\t%s\t%d\t%.1f\t%s\t%s\t%s\n"
                     % (k, ch, d0, split, st, 0.5 * st, wdir, src, comment.strip()))
    counts = {}
    for ch, d0, split, *_ in rows:
        counts.setdefault(ch, {"train": 0, "test": 0})[split] += 1
    return {"n_frames": len(rows), "n_atoms": len(symbols), "counts": counts,
            "windows": sorted(set(r[4] for r in rows)), "skipped": skipped,
            "sources": [{"path": p, "sha256": h} for p, h in sources_used]}


def git_state():
    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"],
                                   universal_newlines=True).strip()
    dirty = subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"],
                                    universal_newlines=True).strip()
    return head, bool(dirty)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("windows", nargs="+", help="window dirs (each with window.json)")
    ap.add_argument("--out", required=True, help="output dir (must not exist)")
    ap.add_argument("--first", type=int, default=550)
    ap.add_argument("--last", type=int, default=1500)
    ap.add_argument("--every", type=int, default=50)
    ap.add_argument("--test-delta0", type=float, nargs="+", required=True,
                    help="δ0 of the windows held out for testing (Å)")
    ap.add_argument("--skip-incomplete", action="store_true",
                    help="skip (and list) windows without every step, instead of failing")
    a = ap.parse_args(argv)
    head, dirty = git_state()
    if dirty:
        print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
        return 1
    if os.path.exists(a.out):
        print("refusing: %s exists" % a.out, file=sys.stderr)
        return 1
    steps = list(range(a.first, a.last + 1, a.every))
    summary = select(a.windows, steps, a.test_delta0, a.out, a.skip_incomplete)
    files = {f: sha256(os.path.join(a.out, f))
             for f in ("frames.xyz", "COORD.xyz", "manifest.tsv")}
    info = {"argv": [os.path.relpath(__file__, REPO)] + (argv or sys.argv[1:]),
            "commit": head, "date": datetime.datetime.now().isoformat(timespec="seconds"),
            "host": socket.gethostname(), "steps": steps,
            "test_delta0": sorted(a.test_delta0), "files": files}
    info.update(summary)
    with open(os.path.join(a.out, "selection.json"), "w") as fh:
        json.dump(info, fh, indent=1)
        fh.write("\n")
    print("%d frames (%d atoms) from %d windows -> %s"
          % (summary["n_frames"], summary["n_atoms"], len(summary["windows"]), a.out))
    for ch in sorted(summary["counts"]):
        print("  %s: train %d, test %d" % (ch, summary["counts"][ch]["train"],
                                           summary["counts"][ch]["test"]))
    for s in summary["skipped"]:
        print("  skipped: " + s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
