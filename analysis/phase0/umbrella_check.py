#!/usr/bin/env python3
"""Quality checks of the Part C umbrella windows (docs/phase0-event-audit.md, Part C).

Per complete window (last step = STEPS of its input):
- input: restraint atoms, target and K, STEPS, TIMESTEP, TEMPERATURE as in window.json and
  the Part C design (UMB.inp and, if present, the last UMB-part.inp);
- parts: part1/, part2/, ..., then the window dir; steps covered, missing and written
  twice (later copy kept, as q0a_audit.read_xyz), largest difference between the two
  copies of a repeated step (potential energy, positions);
- continuity: largest per-step atomic displacement and step-to-step change of the
  conserved quantity, at part boundaries vs inside the parts;
- temperature: mean over the first 250 fs, mean, std, min, max over t > 250 fs;
- conserved quantity: drift (linear fit over the window), meV/atom/ps;
- start: step 0 equals COORD.xyz; for a chained window COORD.xyz equals the last frame
  (step STEPS) of its neighbour (window.json start_from).
- reaction coordinate: δ(t) = d(D-H) - d(A-H), minimum image (the CP2K CV; atoms from
  window.json), every step, in delta/<channel>_<window>.tsv; mean, std, min, max over
  t > 250 fs; δ at step 0 vs window.json start_delta, where the window has one.
Window overlap (Part D) is not computed here.

Usage (analysis env), from the repo root:
  source /home/eudes/miniforge3/etc/profile.d/conda.sh && conda activate analysis
  python -I analysis/phase0/umbrella_check.py --out <dir> runs/umbrella/v3/E1/w* ...
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import q0a_audit as q  # noqa: E402

HA_MEV = 27211.386          # meV per Hartree
DISCARD_FS = 250.0          # Part D: first 250 fs of each window discarded
DESIGN = {"K": 60.0, "STEPS": 1500, "TIMESTEP": 0.5, "TEMPERATURE": 300.0}   # Part C
TOL_X = 1e-6                # Å, identity of start geometries (10-decimal text)
TOL_D = 5.1e-5              # Å, start_delta is rounded to 4 decimals (make_windows.py)

COLS = ["channel", "window", "dir", "status", "last_step", "parts", "missing_steps",
        "repeated_steps", "rep_max_dEpot_Ha", "rep_max_dx_A", "input", "start",
        "disp_max_A", "disp_max_boundary_A", "dcons_max_meV_atom",
        "dcons_max_boundary_meV_atom", "cons_drift_meV_atom_ps", "T_mean_0_250",
        "T_mean", "T_std", "T_min", "T_max", "delta0", "delta_step0_A", "delta_mean_A",
        "delta_std_A", "delta_min_A", "delta_max_A"]


def read_input(path):
    txt = open(path).read()

    def one(pat):
        m = re.search(pat, txt, re.M)
        return m.group(1) if m else None
    atoms = one(r"^\s*ATOMS\s+([\d\s]+?)\s*$")
    return {"ATOMS": [int(a) for a in atoms.split()] if atoms else None,
            "TARGET": float(one(r"^\s*TARGET\s+\[angstrom\]\s+(\S+)")),
            "K": float(one(r"^\s*K\s+\[kcalmol\*angstrom\^-2\]\s+(\S+)")),
            "STEPS": int(one(r"^\s*STEPS\s+(\d+)")),
            "TIMESTEP": float(one(r"^\s*TIMESTEP\s+(\S+)")),
            "TEMPERATURE": float(one(r"^\s*TEMPERATURE\s+(\S+)"))}


def check_input(wdir, meta):
    """-> (text, steps); text 'ok' or the mismatches."""
    want_atoms = [meta["donor"] + 1, meta["H"] + 1, meta["acceptor"] + 1, meta["H"] + 1]
    bad = []
    inp = read_input(os.path.join(wdir, "UMB.inp"))
    for name in ("UMB.inp", "UMB-part.inp"):
        path = os.path.join(wdir, name)
        if not os.path.exists(path):
            continue
        r = read_input(path)
        if r["ATOMS"] != want_atoms:
            bad.append("%s ATOMS %s" % (name, r["ATOMS"]))
        if abs(r["TARGET"] - meta["delta0"]) > 1e-9:
            bad.append("%s TARGET %s" % (name, r["TARGET"]))
        for k in ("K", "TIMESTEP", "TEMPERATURE"):
            if abs(r[k] - DESIGN[k]) > 1e-9:
                bad.append("%s %s %s" % (name, k, r[k]))
    if inp["STEPS"] != DESIGN["STEPS"]:
        bad.append("UMB.inp STEPS %s" % inp["STEPS"])
    return ("ok" if not bad else "; ".join(bad)), inp["STEPS"]


def sources(wdir):
    parts = [d for d in os.listdir(wdir) if re.match(r"^part\d+$", d)
             and os.path.isdir(os.path.join(wdir, d))]
    parts.sort(key=lambda d: int(d[4:]))
    return [os.path.join(wdir, d) for d in parts] + [wdir]


def read_ener(path):
    a = np.loadtxt(path, comments="#", ndmin=2)
    return a  # step, time fs, kin, temp K, pot Ha, cons Ha, used s


def last_ener_step(wdir):
    path = os.path.join(wdir, "UMB-1.ener")
    if not os.path.exists(path):
        return None
    last = None
    with open(path) as fh:
        for line in fh:
            p = line.split()
            if p and not p[0].startswith("#") and len(p) >= 7:
                last = int(p[0])
    return last


def merge(srcs):
    """Merge ener and positions over the sources, later copy of a step kept.

    -> dict with ener rows (n,7) and positions (n,N,3) on the same sorted steps, the
    source index of each step, part ranges, repeated-step differences.
    """
    ener, epart, pos, ppart = {}, {}, {}, {}
    rep_dE, rep_dx = [], []
    ranges = []
    symbols = None
    for i, s in enumerate(srcs):
        e = read_ener(os.path.join(s, "UMB-1.ener"))
        sym, steps, _, x, _ = q.read_xyz(os.path.join(s, "UMB-pos-1.xyz"))
        symbols = symbols or sym
        if sym != symbols:
            raise ValueError("%s: atom order differs from the first part" % s)
        ranges.append("%d-%d" % (int(e[0, 0]), int(e[-1, 0])))
        for row in e:
            st = int(row[0])
            if st in ener:
                rep_dE.append(abs(row[4] - ener[st][4]))
            ener[st], epart[st] = row, i
        for st, xi in zip(steps, x):
            st = int(st)
            if st in pos:
                rep_dx.append(float(np.abs(xi - pos[st]).max()))
            pos[st], ppart[st] = xi, i
    est = sorted(ener)
    pst = sorted(pos)
    return {"ener_steps": np.array(est), "ener": np.array([ener[s] for s in est]),
            "ener_part": np.array([epart[s] for s in est]),
            "pos_steps": np.array(pst), "pos": np.stack([pos[s] for s in pst]),
            "pos_part": np.array([ppart[s] for s in pst]), "ranges": ranges,
            "n_rep": len(rep_dE), "rep_dE": max(rep_dE) if rep_dE else None,
            "rep_dx": max(rep_dx) if rep_dx else None}


def read_coord(path):
    rows = [l.split() for l in open(path) if l.strip()]
    return np.array([r[1:4] for r in rows], dtype=float)


def cell_length(wdir):
    m = re.search(r"^\s*ABC\s+(\S+)\s+(\S+)\s+(\S+)", open(os.path.join(wdir, "UMB.inp")).read(),
                  re.M)
    abc = [float(v) for v in m.groups()]
    if max(abc) - min(abc) > 1e-9:
        raise ValueError("%s: non-cubic cell %s" % (wdir, abc))
    return abc[0]


def delta(x, d, h, a, L):
    """δ = d(D-H) - d(A-H), minimum image; x (n, N, 3) -> (n,), Å."""
    dh = np.sqrt((q.mic(x[:, h] - x[:, d], L) ** 2).sum(-1))
    ah = np.sqrt((q.mic(x[:, h] - x[:, a], L) ** 2).sum(-1))
    return dh - ah


def write_delta(path, series):
    steps, t, dlt = series
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write("step\ttime_fs\tdelta_A\n")
        fh.writelines("%d\t%.1f\t%.6f\n" % r for r in zip(steps, t, dlt))


def fmt(v, f="%.3f"):
    return "" if v is None else (f % v)


def check_window(wdir, meta):
    row = {"channel": meta["channel"], "window": os.path.basename(wdir.rstrip("/")),
           "dir": os.path.relpath(wdir, REPO)}
    inp_text, steps = check_input(wdir, meta)
    row["input"] = inp_text
    last = last_ener_step(wdir)
    row["last_step"] = "" if last is None else last
    if last != steps:
        row["status"] = "incomplete"
        return row, None, None
    row["status"] = "complete"
    m = merge(sources(wdir))
    n_at = m["pos"].shape[1]
    L = cell_length(wdir)
    row["parts"] = ";".join(m["ranges"])
    full = set(range(0, steps + 1))
    miss_e = sorted(full - set(m["ener_steps"].tolist()))
    miss_p = sorted(full - set(m["pos_steps"].tolist()))
    row["missing_steps"] = "ener %d, pos %d" % (len(miss_e), len(miss_p))
    row["repeated_steps"] = m["n_rep"]
    row["rep_max_dEpot_Ha"] = fmt(m["rep_dE"], "%.2e")
    row["rep_max_dx_A"] = fmt(m["rep_dx"], "%.2e")
    # continuity between consecutive steps; a pair across a part boundary is "boundary"
    ps, pp = m["pos_steps"], m["pos_part"]
    consec = np.diff(ps) == 1
    disp = np.array([np.sqrt((q.mic(m["pos"][k + 1] - m["pos"][k], L) ** 2).sum(-1)).max()
                     for k in range(len(ps) - 1)])
    bnd = consec & (pp[1:] != pp[:-1])
    inner = consec & ~bnd
    row["disp_max_A"] = fmt(disp[inner].max() if inner.any() else None, "%.4f")
    row["disp_max_boundary_A"] = fmt(disp[bnd].max() if bnd.any() else None, "%.4f")
    es, e, ep = m["ener_steps"], m["ener"], m["ener_part"]
    ec = np.diff(es) == 1
    dcons = np.abs(np.diff(e[:, 5])) * HA_MEV / n_at
    eb = ec & (ep[1:] != ep[:-1])
    ei = ec & ~eb
    ei[0] = False   # step 0 -> 1: thermostat start, not a continuity test
    row["dcons_max_meV_atom"] = fmt(dcons[ei].max() if ei.any() else None, "%.4f")
    row["dcons_max_boundary_meV_atom"] = fmt(dcons[eb].max() if eb.any() else None, "%.4f")
    t_ps = e[:, 1] / 1000.0
    row["cons_drift_meV_atom_ps"] = fmt(np.polyfit(t_ps, e[:, 5], 1)[0] * HA_MEV / n_at,
                                        "%.3f")
    early, kept = e[:, 1] <= DISCARD_FS, e[:, 1] > DISCARD_FS
    T = e[:, 3]
    row["T_mean_0_250"] = fmt(T[early].mean(), "%.1f")
    row["T_mean"] = fmt(T[kept].mean(), "%.1f")
    row["T_std"] = fmt(T[kept].std(), "%.1f")
    row["T_min"] = fmt(T[kept].min(), "%.1f")
    row["T_max"] = fmt(T[kept].max(), "%.1f")
    # start geometry
    notes = []
    coord = os.path.join(wdir, "COORD.xyz")
    if not os.path.exists(coord):
        notes.append("no COORD.xyz")
    elif ps[0] != 0:
        notes.append("no step 0 in positions")
    else:
        dx = float(np.abs(read_coord(coord) - m["pos"][0]).max())
        notes.append("step0=COORD" if dx < TOL_X else "step0-COORD %.1e A" % dx)
    ends = {"first": m["pos"][0] if ps[0] == 0 else None,
            "last": m["pos"][-1] if ps[-1] == steps else None,
            "coord": read_coord(coord) if os.path.exists(coord) else None}
    # reaction coordinate
    dlt = delta(m["pos"], meta["donor"], meta["H"], meta["acceptor"], L)
    tpos = ps * DESIGN["TIMESTEP"]
    kept_d = dlt[tpos > DISCARD_FS]
    row["delta0"] = meta["delta0"]
    row["delta_step0_A"] = fmt(dlt[0] if ps[0] == 0 else None, "%.4f")
    for k, f in (("mean", np.mean), ("std", np.std), ("min", np.min), ("max", np.max)):
        row["delta_%s_A" % k] = fmt(f(kept_d) if kept_d.size else None, "%.4f")
    sd = meta.get("start_delta")
    if sd is not None and ps[0] == 0:
        dd = abs(float(dlt[0]) - sd)
        notes.append("delta step0=start_delta" if dd <= TOL_D
                     else "delta step0-start_delta %.1e A" % dd)
    row["start"] = ", ".join(notes)
    return row, ends, (ps, tpos, dlt)


def git_state():
    head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], stdout=subprocess.PIPE,
                          universal_newlines=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", REPO, "status", "--porcelain"],
                           stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
    return head, bool(dirty)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="output dir (created)")
    ap.add_argument("windows", nargs="+", help="window dirs (with window.json)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    rows, ends, metas = [], {}, {}
    for w in a.windows:
        w = os.path.abspath(w)
        if not os.path.exists(os.path.join(w, "window.json")):
            continue
        meta = json.load(open(os.path.join(w, "window.json")))
        row, e, ser = check_window(w, meta)
        rows.append(row)
        if ser is not None:
            name = "%s_%s.tsv" % (row["channel"], row["window"])
            write_delta(os.path.join(a.out, "delta", name), ser)
        metas[w] = meta
        if e is not None:
            ends[w] = e
        print("%s %s %s" % (row["channel"], row["window"], row["status"]), file=sys.stderr)
    # chain: COORD.xyz of a window = last frame of its neighbour
    for row in rows:
        w = os.path.join(REPO, row["dir"])
        sf = metas[w].get("start_from")
        if row["status"] != "complete":
            continue
        if not sf:
            row["start"] += ", no chain"
            continue
        nb = os.path.join(os.path.dirname(w), sf)
        if nb not in ends or ends[nb]["last"] is None:
            row["start"] += ", neighbour %s not checked" % sf
        else:
            dx = float(np.abs(ends[w]["coord"] - ends[nb]["last"]).max())
            row["start"] += (", COORD=%s last" % sf if dx < TOL_X
                             else ", COORD-%s last %.1e A" % (sf, dx))
    rows.sort(key=lambda r: (r["channel"], float(r["window"][1:])))
    q.write_tsv(os.path.join(a.out, "umbrella_check.tsv"), rows, COLS)
    head, dirty = git_state()
    json.dump({"script": os.path.relpath(os.path.abspath(__file__), REPO), "commit": head,
               "dirty_tree": dirty, "date": datetime.datetime.now().isoformat(timespec="seconds"),
               "argv": sys.argv, "discard_fs": DISCARD_FS, "design": DESIGN,
               "delta": "d(D-H) - d(A-H), minimum image, A; stats over t > discard_fs"},
              open(os.path.join(a.out, "umbrella_check.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
