#!/usr/bin/env python3
"""EXPLORATORY (no claim, not part of the fixed Q0a rule): which donor -> acceptor pairs
the short proton excursions in the legacy AIMD involve, and whether protons are shared.

For every H in every frame: D = its reference host (frame 0), A = the nearest other heavy
atom, delta = d(D-H) - d(A-H) (delta > 0: H closer to A than to D). Reported per
temperature and class pair: H-frames with delta > 0, excursion episodes (consecutive frames
with delta > 0 toward the same A) and their durations, H-frames with |delta| < 0.1 Å
("shared"), and the delta histogram above -0.5 Å. Classes as in q0a_audit.py, plus Cl split
into Cl_Zn / Cl by the first minimum of the 300 K Zn-Cl g(r).

Usage (analysis env): python -I analysis/phase0/q0a_explore.py --out <dir> <set_dir> [...]
"""
import argparse
import collections
import datetime
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q0a_audit as q  # noqa: E402

SHARED = 0.1                    # Å, |delta| below this counts as shared (exploratory)
H_LO, H_HI, H_BIN = -0.5, 1.0, 0.02


def label(dc, ac):
    if dc.startswith("O_w"):
        if ac.startswith("O_u"):
            return "E1"
        if ac.startswith("O_w"):
            return "E2"
        if ac.startswith("Cl"):
            return "E3"
    if dc == "N_u":
        return "urea N-H"
    return "other"


def zn_cl_cut(runs):
    edges = np.arange(0.0, q.GR_MAX + q.GR_BIN / 2, q.GR_BIN)
    counts = np.zeros(len(edges) - 1)
    for r in runs:
        if r["T"] != 300:
            continue
        t = r["topo"]
        for x in r["pos"]:
            counts += np.histogram(q.dist(x[t["Zn"]], x[t["Cl"]], r["L"]).ravel(), edges)[0]
    return q.first_minimum(edges, counts)


def classes(atoms, x, topo, L, cut_o, cut_cl):
    """Class name of each heavy atom index in `atoms` for frame x."""
    sym = topo["sym"][atoms]
    out = np.empty(len(atoms), dtype=object)
    dzn = q.dist(x[atoms], x[topo["Zn"]], L).min(1)
    o_pos = {int(a): k for k, a in enumerate(topo["O"])}
    for i, (a, s) in enumerate(zip(atoms, sym)):
        if s == "O":
            urea = topo["o_is_urea"][o_pos[int(a)]]
            bound = dzn[i] < (cut_o["O_u"] if urea else cut_o["O_w"])
            out[i] = ("O_u" if urea else "O_w") + ("Zn" if bound else "")
        elif s == "Cl":
            out[i] = "Cl_Zn" if dzn[i] < cut_cl else "Cl"
        elif s == "N":
            out[i] = "N_u"
        else:
            out[i] = s
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="exploratory proton-excursion analysis")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cutoffs", required=True, help="q0a_meta.json of the Q0a run")
    ap.add_argument("sets", nargs="+")
    args = ap.parse_args(argv)
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    head, dirty = q.git_state(repo)
    if dirty:
        sys.exit("refusing to run: the repo tree is not clean\n" + dirty)
    os.makedirs(args.out, exist_ok=False)
    cut_o = {k: v["r_min"] for k, v in json.load(open(args.cutoffs))["zn_o_cutoffs"].items()}

    runs = []
    for d in args.sets:
        d = os.path.abspath(os.path.expanduser(d))
        L = q.read_cell(os.path.join(d, "PRODUCTION.out"))
        sym, steps, times, pos, info = q.read_xyz(os.path.join(d, "PRODUCTION-pos-1.xyz"))
        runs.append(dict(name=os.path.basename(d), T=int(os.path.basename(os.path.dirname(d))),
                         L=L, times=times, pos=pos, topo=q.topology(sym, pos[0], L)))
        print("read", runs[-1]["T"], runs[-1]["name"], flush=True)
    cl_peak, cut_cl = zn_cl_cut(runs)
    print("Zn-Cl peak %.2f, cutoff %.2f" % (cl_peak, cut_cl), flush=True)

    edges = np.arange(H_LO, H_HI + H_BIN / 2, H_BIN)
    hist = collections.defaultdict(lambda: np.zeros(len(edges) - 1, dtype=int))
    stat = collections.defaultdict(lambda: {"hframes_pos": 0, "hframes_shared": 0,
                                            "episodes": [], "min_DA_shared": np.inf,
                                            "runs": set()})
    for r in runs:
        t, L, T = r["topo"], r["L"], r["T"]
        H, heavy, ref = t["H"], t["heavy"], t["ref_host"]
        col = {int(a): k for k, a in enumerate(heavy)}
        rcol = np.array([col[int(a)] for a in ref])
        nf, nh = len(r["pos"]), len(H)
        acc = np.full((nf, nh), -1)
        for f, x in enumerate(r["pos"]):
            dm = q.dist(x[H], x[heavy], L)
            dref = dm[np.arange(nh), rcol]
            dm[np.arange(nh), rcol] = np.inf
            ja = dm.argmin(1)
            delta = dref - dm[np.arange(nh), ja]
            sel = np.flatnonzero(delta > H_LO)
            if not len(sel):
                continue
            A = heavy[ja[sel]]
            D = ref[sel]
            cls = classes(np.unique(np.r_[A, D]), x, t, L, cut_o, cut_cl)
            cmap = dict(zip(np.unique(np.r_[A, D]).tolist(), cls))
            dDA = np.sqrt((q.mic(x[D] - x[A], L) ** 2).sum(1))
            for k, j in enumerate(sel):
                key = (T, cmap[int(D[k])], cmap[int(A[k])])
                dl = delta[j]
                if dl < H_HI:
                    hist[key][int((dl - H_LO) // H_BIN)] += 1
                s = stat[key]
                if dl > 0:
                    s["hframes_pos"] += 1
                    s["runs"].add(r["name"])
                    acc[f, j] = A[k]
                if abs(dl) < SHARED:
                    s["hframes_shared"] += 1
                    s["min_DA_shared"] = min(s["min_DA_shared"], float(dDA[k]))
        # episodes: consecutive frames with delta > 0 toward the same acceptor
        for j in range(nh):
            st, en, val = q.segments(acc[:, j])
            for s0, e0, a in zip(st, en, val):
                if a < 0:
                    continue
                x = r["pos"][s0]
                cls = classes(np.array([ref[j], a]), x, t, L, cut_o, cut_cl)
                stat[(T, cls[0], cls[1])]["episodes"].append(
                    float(r["times"][e0] - r["times"][s0] + 0.5))
        print("scanned", T, r["name"], flush=True)

    rows = []
    for (T, dc, ac), s in sorted(stat.items()):
        ep = np.array(s["episodes"]) if s["episodes"] else np.array([])
        if not (s["hframes_pos"] or s["hframes_shared"]):
            continue
        rows.append({"T": T, "donor_class": dc, "acceptor_class": ac, "label": label(dc, ac),
                     "hframes_delta_gt0": s["hframes_pos"], "episodes": len(ep),
                     "episode_median_fs": float(np.median(ep)) if len(ep) else None,
                     "episode_max_fs": float(ep.max()) if len(ep) else None,
                     "hframes_shared": s["hframes_shared"],
                     "min_DA_shared": None if np.isinf(s["min_DA_shared"])
                     else round(s["min_DA_shared"], 3),
                     "runs": ",".join(sorted(s["runs"]))})
    cols = list(rows[0].keys()) if rows else ["T"]
    q.write_tsv(os.path.join(args.out, "explore_pairs.tsv"), rows, cols)
    hrows = [{"T": T, "donor_class": dc, "acceptor_class": ac, "delta_lo": round(edges[i], 3),
              "count": int(c)}
             for (T, dc, ac), h in sorted(hist.items()) for i, c in enumerate(h) if c]
    q.write_tsv(os.path.join(args.out, "explore_delta_hist.tsv"), hrows,
                ["T", "donor_class", "acceptor_class", "delta_lo", "count"])
    with open(os.path.join(args.out, "explore_meta.json"), "w") as fh:
        json.dump({"exploratory": True, "commit": head, "argv": sys.argv,
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "zn_o_cutoffs": cut_o, "zn_cl": {"r_peak": cl_peak, "r_min": cut_cl},
                   "shared_abs_delta": SHARED}, fh, indent=1)
    print("written to", args.out)


if __name__ == "__main__":
    main()
