#!/usr/bin/env python3
"""Part B frames: one frame per channel and grid value of δ (docs/phase0-event-audit.md,
Part B, Frames; amended 2026-12-11).

Rule: for each δ in GRID, the last frame of the window centred there (for ±0.15, which have
no window: the window at ±0.1, then ±0.2) whose δ lies within 0.05 Å of the grid value; a
grid value with no such frame is reported and left out.

Per channel dir (window dirs w*/ with window.json, as umbrella_check.py reads them):
  - a window is used only if complete (last .ener step = STEPS of UMB.inp);
  - trajectory = part1/, part2/, ..., then the window dir; a step written twice keeps its
    later copy (umbrella_check.merge); δ = d(D-H) - d(A-H), minimum image
    (umbrella_check.delta);
  - checks: the δ series of each window used equals the umbrella_check run's
    delta/<channel>_<window>.tsv (6 decimals); each chosen frame equals its step in the
    source file that holds the kept copy (max |dx| = 0); the written frames read back equal
    the source; |δ - grid| <= 0.05; same elements and order in every frame.
Output (a new dir; clean tree; commit recorded): <channel>.xyz (key=value comment line,
0-based atom indices, positions as in the source), manifest.tsv, selection.json.

Usage (analysis env), from the repo root:
  source /home/eudes/miniforge3/etc/profile.d/conda.sh && conda activate analysis
  python -I analysis/phase0/partb_frames.py --delta-dir <umbrella_check out>/delta \
      --out runs/phase0/partB/frames runs/umbrella/v3/E1 runs/umbrella/v2/E2 runs/umbrella/v3/E3
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import q0a_audit as q  # noqa: E402
import umbrella_check as uc  # noqa: E402

REPO = uc.REPO
GRID = (-0.7, -0.5, -0.3, -0.15, 0.0, 0.15, 0.3, 0.5, 0.7)    # Å
TOL = 0.05                  # Å, |δ - grid value|
SERIES_TOL = 5.1e-7         # Å, δ series written with 6 decimals
MANIFEST = ("channel", "grid_A", "window", "step", "time_fs", "delta_A", "source",
            "donor", "H", "acceptor", "cell_A")


def candidates(g):
    """Window centres to try for a grid value, in order."""
    if abs(abs(g) - 0.15) < 1e-9:
        s = 1.0 if g > 0 else -1.0
        return [0.1 * s, 0.2 * s]
    return [g]


def wname(c):
    return "w%+.2f" % (round(c, 2) + 0.0)       # + 0.0: no "w-0.00"


def last_within(dlt, g):
    """Index of the last frame with |δ - g| <= TOL, or None."""
    ok = np.nonzero(np.abs(dlt - g) <= TOL)[0]
    return None if ok.size == 0 else int(ok[-1])


def read_series(path):
    a = np.loadtxt(path, skiprows=1, ndmin=2)
    return a[:, 0].astype(int), a[:, 2]


def load_window(wdir, delta_dir):
    """Complete window -> dict(meta, L, steps, pos, part, srcs, delta); ValueError otherwise."""
    with open(os.path.join(wdir, "window.json")) as fh:
        meta = json.load(fh)
    want = uc.read_input(os.path.join(wdir, "UMB.inp"))["STEPS"]
    last = uc.last_ener_step(wdir)
    if last != want:
        raise ValueError("%s: incomplete (last step %s of %d)" % (wdir, last, want))
    srcs = uc.sources(wdir)
    m = uc.merge(srcs)
    L = uc.cell_length(wdir)
    dlt = uc.delta(m["pos"], meta["donor"], meta["H"], meta["acceptor"], L)
    name = os.path.basename(wdir.rstrip("/"))
    st, ds = read_series(os.path.join(delta_dir, "%s_%s.tsv" % (meta["channel"], name)))
    if not np.array_equal(st, m["pos_steps"]):
        raise ValueError("%s: steps differ from the δ series file" % wdir)
    diff = float(np.abs(ds - dlt).max())
    if diff > SERIES_TOL:
        raise ValueError("%s: δ differs from the series file by %.1e A" % (wdir, diff))
    return {"meta": meta, "L": L, "steps": m["pos_steps"], "pos": m["pos"],
            "part": m["pos_part"], "srcs": srcs, "delta": dlt, "name": name}


def select(channel_dirs, delta_dir):
    """-> (records, missing, notes); ValueError on a failed check."""
    records, missing, notes = [], [], []
    for cdir in channel_dirs:
        wdirs = {os.path.basename(w): w for w in sorted(glob.glob(os.path.join(cdir, "w*")))
                 if os.path.isfile(os.path.join(w, "window.json"))}
        cache = {}
        for g in GRID:
            chosen = None
            for c in candidates(g):
                name = wname(c)
                if name not in wdirs:
                    notes.append("%s: no window %s" % (cdir, name))
                    continue
                if name not in cache:
                    cache[name] = load_window(os.path.abspath(wdirs[name]), delta_dir)
                W = cache[name]
                k = last_within(W["delta"], g)
                if k is not None:
                    chosen = (W, k)
                    break
            if chosen is None:
                missing.append((cdir, g))
                continue
            W, k = chosen
            meta, step = W["meta"], int(W["steps"][k])
            src = W["srcs"][int(W["part"][k])]
            sym, st, _, x, _ = q.read_xyz(os.path.join(src, "UMB-pos-1.xyz"))
            j = int(np.nonzero(st == step)[0][0])
            dx = float(np.abs(x[j] - W["pos"][k]).max())
            if dx != 0.0:
                raise ValueError("%s step %d: differs from %s by %.1e A"
                                 % (W["name"], step, src, dx))
            d_src = float(uc.delta(x[j:j + 1], meta["donor"], meta["H"], meta["acceptor"],
                                   W["L"])[0])
            if abs(d_src - g) > TOL:
                raise ValueError("%s step %d: δ %.4f outside the grid value %.2f" %
                                 (W["name"], step, d_src, g))
            records.append({"channel": meta["channel"], "grid_A": g, "window": W["name"],
                            "step": step, "time_fs": step * uc.DESIGN["TIMESTEP"],
                            "delta_A": d_src, "source": os.path.relpath(src, REPO),
                            "donor": meta["donor"], "H": meta["H"],
                            "acceptor": meta["acceptor"], "cell_A": W["L"],
                            "symbols": sym, "pos": x[j]})
    syms = {tuple(r["symbols"]) for r in records}
    if len(syms) > 1:
        raise ValueError("elements or atom order differ between frames")
    return records, missing, notes


def comment(r):
    return ("channel=%s grid=%+.2f window=%s step=%d time_fs=%.1f delta=%.6f donor=%d H=%d "
            "acceptor=%d cell=%.4f indices=0-based"
            % (r["channel"], r["grid_A"], r["window"], r["step"], r["time_fs"], r["delta_A"],
               r["donor"], r["H"], r["acceptor"], r["cell_A"]))


def read_frames(path):
    """Our xyz -> [(dict from the comment, symbols, (N,3) positions)]."""
    out = []
    with open(path) as fh:
        while True:
            head = fh.readline()
            if not head.strip():
                break
            n = int(head)
            kv = dict(t.split("=", 1) for t in fh.readline().split())
            rows = [fh.readline().split() for _ in range(n)]
            out.append((kv, [r[0] for r in rows], np.array([r[1:4] for r in rows], dtype=float)))
    return out


def write_outputs(out, records):
    """Write <channel>.xyz and manifest.tsv; read the xyz back and compare. -> file list."""
    os.makedirs(out)
    files = []
    for ch in sorted({r["channel"] for r in records}):
        rs = [r for r in records if r["channel"] == ch]
        path = os.path.join(out, "%s.xyz" % ch)
        with open(path, "w") as fh:
            for r in rs:
                fh.write("%d\n%s\n" % (len(r["symbols"]), comment(r)))
                fh.writelines("%s %.10f %.10f %.10f\n" % ((s,) + tuple(p))
                              for s, p in zip(r["symbols"], r["pos"]))
        back = read_frames(path)
        if len(back) != len(rs):
            raise ValueError("%s: %d frames read back, %d written" % (path, len(back), len(rs)))
        for (kv, sym, x), r in zip(back, rs):
            same = (sym == r["symbols"] and np.array_equal(x, r["pos"])
                    and int(kv["step"]) == r["step"])
            if not same:
                raise ValueError("%s: frame %s step %s does not read back"
                                 % (path, kv.get("window"), kv.get("step")))
        files.append(path)
    path = os.path.join(out, "manifest.tsv")
    with open(path, "w") as fh:
        fh.write("\t".join(MANIFEST) + "\n")
        for r in records:
            fh.write("\t".join(("%+.2f" % r[c]) if c == "grid_A" else ("%.6f" % r[c])
                               if c == "delta_A" else str(r[c]) for c in MANIFEST) + "\n")
    files.append(path)
    return files


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("channel_dirs", nargs="+", help="dirs holding the window dirs w*/")
    ap.add_argument("--delta-dir", required=True, help="umbrella_check.py output delta/")
    ap.add_argument("--out", required=True, help="output dir (must not exist)")
    a = ap.parse_args(argv)
    head, dirty = uc.git_state()
    if dirty:
        print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
        return 1
    if os.path.exists(a.out):
        print("refusing: %s exists" % a.out, file=sys.stderr)
        return 1
    try:
        records, missing, notes = select(a.channel_dirs, a.delta_dir)
    except (OSError, ValueError, KeyError, IndexError) as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    for r in records:
        print("%s %+.2f  %s step %4d  δ %+.4f" % (r["channel"], r["grid_A"], r["window"],
                                                 r["step"], r["delta_A"]))
    for n in notes:
        print("note: " + n)
    for cdir, g in missing:
        print("missing: %s grid %+.2f (no frame within %.2f A)" % (cdir, g, TOL))
    files = write_outputs(a.out, records)
    run_json = os.path.join(os.path.dirname(os.path.abspath(a.delta_dir)), "umbrella_check.json")
    src_commit = None
    if os.path.exists(run_json):
        with open(run_json) as fh:
            src_commit = json.load(fh).get("commit")
    with open(os.path.join(a.out, "selection.json"), "w") as fh:
        json.dump({"script": os.path.relpath(os.path.abspath(__file__), REPO), "commit": head,
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "argv": sys.argv, "grid_A": GRID, "tol_A": TOL,
                   "delta_dir": os.path.relpath(os.path.abspath(a.delta_dir), REPO),
                   "delta_run_commit": src_commit,
                   "frames": len(records),
                   "missing": [[os.path.relpath(os.path.abspath(c), REPO), g] for c, g in missing],
                   "sha256": {os.path.basename(f): sha256(f) for f in files}}, fh, indent=1)
    print("wrote %s: %d frames, %d missing" % (a.out, len(records), len(missing)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
