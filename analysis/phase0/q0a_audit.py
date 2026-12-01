#!/usr/bin/env python3
"""Q0a: audit of the legacy AIMD runs for proton transfers.

Method and reading rule: docs/phase0-event-audit.md, Part A (fixed 2026-12-01).
Descriptive counts only: no verdict, no rate.

Run on neumann with the `analysis` conda env, activated explicitly:
  source /home/eudes/miniforge3/etc/profile.d/conda.sh && conda activate analysis
  python -I analysis/phase0/q0a_audit.py --out runs/phase0/q0a/<tag> <set_dir> [...]

Each set dir holds PRODUCTION-pos-1.xyz, PRODUCTION.out and REFTRAJ-pos-1.xyz. The
temperature is the name of the set dir's parent (300, 400, 500). The cell is read from
the "MD_INI| Cell lengths [ang]" lines of PRODUCTION.out (all blocks must agree, cubic).
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

import numpy as np

# Rule parameters (docs/phase0-event-audit.md, Part A)
TAU_MAIN = 100.0            # fs: an event keeps its new host at least this long
TAU_SENS = (50.0, 200.0)    # fs: sensitivity only
HH_MIN = 1.0                # Å: H-H health flag
UREA_BREAK = 2.0            # Å: urea N or O to its reference C, health flag
HEAVY = ("O", "N", "Cl", "Zn", "C")
# Implementation parameters (fixed with the rule, before any data were read)
UREA_TOPO = 1.6             # Å: frame-0 check that each urea C has 1 O and 2 N bonded
GR_BIN, GR_MAX = 0.02, 4.0  # Å: Zn-O histogram
GR_PEAK = (1.8, 2.6)        # Å: window for the first Zn-O peak
GR_SEARCH = 1.5             # Å: first minimum searched within peak + this
GR_SMOOTH = 5               # bins: running mean before peak/minimum search
EPS = 1e-6

COMMENT_RE = re.compile(r"i\s*=\s*(\d+)\s*,\s*time\s*=\s*([-+0-9.Ee]+)")
CELL_RE = re.compile(r"MD_INI\| Cell lengths \[ang\]\s+(\S+)\s+(\S+)\s+(\S+)")


# ---------------------------------------------------------------- input
def read_xyz(path, by_step=True):
    """CP2K xyz trajectory -> symbols, steps, times, positions, info.

    by_step=True (MD trajectories): frames are ordered by step; a repeated step (restart
    overlap) keeps the later copy, which belongs to the continued trajectory.
    by_step=False (REFTRAJ output, whose step and time labels differ between sets): frames
    are kept in file order, unchanged; identify them with match_frames.
    A truncated last frame is dropped.
    """
    if not by_step:
        return _read_xyz_in_order(path)
    frames = {}
    symbols = None
    n_read = 0
    truncated = False
    with open(path) as fh:
        while True:
            line = fh.readline()
            if not line:
                break
            if not line.strip():
                continue
            n = int(line)
            m = COMMENT_RE.search(fh.readline())
            if m is None:
                raise ValueError("%s: frame %d: no 'i = ..., time = ...' comment" % (path, n_read))
            parts = [fh.readline().split() for _ in range(n)]
            if any(len(p) < 4 for p in parts):
                truncated = True
                break
            syms = [p[0] for p in parts]
            if symbols is None:
                symbols = syms
            elif syms != symbols:
                raise ValueError("%s: atom order changes at frame %d" % (path, n_read))
            frames[int(m.group(1))] = (float(m.group(2)),
                                       np.array([p[1:4] for p in parts], dtype=float))
            n_read += 1
    if not frames:
        raise ValueError("%s: no frames" % path)
    steps = np.array(sorted(frames))
    times = np.array([frames[s][0] for s in steps])
    pos = np.stack([frames[s][1] for s in steps])
    dsteps = np.diff(steps)
    stride = int(np.bincount(dsteps).argmax()) if len(dsteps) else 0
    info = {"frames_read": n_read, "frames_kept": len(steps),
            "repeated_steps_replaced": n_read - len(steps), "truncated_last_frame": truncated,
            "step_first": int(steps[0]), "step_last": int(steps[-1]), "step_stride": stride,
            "gaps": int((dsteps > stride).sum()) if len(dsteps) else 0,
            "time_first_fs": float(times[0]), "time_last_fs": float(times[-1])}
    if len(times) > 1 and not (np.diff(times) > 0).all():
        raise ValueError("%s: time not increasing with step" % path)
    return symbols, steps, times, pos, info


def _read_xyz_in_order(path):
    symbols, pos = None, []
    truncated = False
    with open(path) as fh:
        while True:
            line = fh.readline()
            if not line:
                break
            if not line.strip():
                continue
            n = int(line)
            fh.readline()
            parts = [fh.readline().split() for _ in range(n)]
            if any(len(p) < 4 for p in parts):
                truncated = True
                break
            syms = [p[0] for p in parts]
            if symbols is None:
                symbols = syms
            elif syms != symbols:
                raise ValueError("%s: atom order changes at frame %d" % (path, len(pos)))
            pos.append(np.array([p[1:4] for p in parts], dtype=float))
    if not pos:
        raise ValueError("%s: no frames" % path)
    info = {"frames_read": len(pos), "truncated_last_frame": truncated}
    return symbols, None, None, np.stack(pos), info


def match_frames(sub, full, L, tol=1e-5):
    """Index in `full` of the frame identical (minimum image, within tol Å) to each frame
    of `sub`; -1 if none."""
    out = np.full(len(sub), -1)
    head = full[:, :3, :]
    for i, x in enumerate(sub):
        d = np.abs(mic(head - x[None, :3, :], L)).reshape(len(full), -1).max(1)
        for c in np.flatnonzero(d < tol):
            if np.abs(mic(full[c] - x, L)).max() < tol:
                out[i] = c
                break
    return out


def read_cell(out_path):
    """Cubic cell length (Å) from all MD_INI blocks of a CP2K output; they must agree."""
    cells = set()
    with open(out_path) as fh:
        for line in fh:
            m = CELL_RE.search(line)
            if m:
                cells.add(tuple(round(float(v), 6) for v in m.groups()))
    if len(cells) != 1:
        raise ValueError("%s: cell lengths found: %s" % (out_path, sorted(cells)))
    a, b, c = cells.pop()
    if not (a == b == c):
        raise ValueError("%s: cell not cubic: %s" % (out_path, (a, b, c)))
    return a


# ---------------------------------------------------------------- geometry
def mic(d, L):
    return d - L * np.round(d / L)


def dist(a, b, L):
    """Minimum-image distances between rows of a (n,3) and b (m,3) -> (n,m)."""
    d = mic(a[:, None, :] - b[None, :, :], L)
    return np.sqrt((d * d).sum(-1))


def topology(symbols, x0, L):
    """Frame-0 topology: heavy atoms, O types, urea reference C, H reference hosts."""
    sym = np.array(symbols)
    idx = {e: np.flatnonzero(sym == e) for e in set(symbols)}
    empty = np.array([], dtype=int)
    H, O, N, C = (idx.get(e, empty) for e in ("H", "O", "N", "C"))
    heavy = np.concatenate([idx.get(e, empty) for e in HEAVY])
    o_is_urea = np.zeros(len(O), dtype=bool)
    ref_c = {}
    if len(C):
        dOC = dist(x0[O], x0[C], L)
        o_is_urea = dOC.min(1) < UREA_TOPO
        dNC = dist(x0[N], x0[C], L)
        if not (dNC.min(1) < UREA_TOPO).all():
            raise ValueError("frame 0: a N is not bonded to any C")
        jO, jN = dOC.argmin(1)[o_is_urea], dNC.argmin(1)
        if not ((np.bincount(jO, minlength=len(C)) == 1).all()
                and (np.bincount(jN, minlength=len(C)) == 2).all()):
            raise ValueError("frame 0: a C does not have exactly 1 O and 2 N")
        for a, j in zip(O[o_is_urea], jO):
            ref_c[int(a)] = int(C[j])
        for a, j in zip(N, jN):
            ref_c[int(a)] = int(C[j])
    ref_host = heavy[dist(x0[H], x0[heavy], L).argmin(1)]
    n_h = collections.Counter(ref_host.tolist())
    water_O, urea_O = O[~o_is_urea], O[o_is_urea]
    bad = ([a for a in water_O if n_h.get(int(a), 0) != 2]
           + [a for a in urea_O if n_h.get(int(a), 0) != 0]
           + [a for a in N if n_h.get(int(a), 0) != 2]
           + [a for a in n_h if a not in set(water_O) | set(N)])
    if bad:
        raise ValueError("frame 0: unexpected H count on atoms %s" % sorted(set(map(int, bad))))
    return {"H": H, "O": O, "N": N, "C": C, "Zn": idx.get("Zn", empty),
            "Cl": idx.get("Cl", empty), "heavy": heavy, "o_is_urea": o_is_urea,
            "ref_c": ref_c, "ref_host": ref_host, "sym": sym}


# ---------------------------------------------------------------- Zn-O cutoff
def zn_o_hist(pos, topo, L, urea):
    edges = np.arange(0.0, GR_MAX + GR_BIN / 2, GR_BIN)
    counts = np.zeros(len(edges) - 1)
    sel = topo["O"][topo["o_is_urea"] == urea]
    for x in pos:
        counts += np.histogram(dist(x[topo["Zn"]], x[sel], L).ravel(), edges)[0]
    return edges, counts


def first_minimum(edges, counts):
    """(r_peak, r_min) of the first Zn-O shell; r_min = 0 if there is no peak."""
    r = 0.5 * (edges[1:] + edges[:-1])
    g = counts / r ** 2
    gs = np.convolve(g, np.ones(GR_SMOOTH) / GR_SMOOTH, mode="same")
    win = np.flatnonzero((r >= GR_PEAK[0]) & (r <= GR_PEAK[1]))
    if gs[win].max() <= 0:
        return float("nan"), 0.0
    ipk = win[gs[win].argmax()]
    search = np.flatnonzero((r >= r[ipk]) & (r <= r[ipk] + GR_SEARCH))
    imin = search[gs[search].argmin()]          # first occurrence on ties
    return float(r[ipk]), float(r[imin])


# ---------------------------------------------------------------- events
def segments(series):
    change = np.flatnonzero(np.diff(series)) + 1
    starts = np.r_[0, change]
    ends = np.r_[change - 1, len(series) - 1]
    return starts, ends, series[starts]


def detect_events(series, times, ref, tau):
    """Host changes kept for >= tau (fs).

    Returns [(start_frame, donor, acceptor)] and the stable-host series, which changes
    only at confirmed events. Excursions shorter than tau never change the stable host.
    """
    stable = ref
    events = []
    stable_series = np.full(len(series), ref)
    for s, e, h in zip(*segments(series)):
        if h != stable and times[e] - times[s] >= tau - EPS:
            events.append((int(s), int(stable), int(h)))
            stable = h
            stable_series[s:] = h
    return events, stable_series


def host_class(atom, frame, topo, znb):
    s = topo["sym"][atom]
    if s == "O":
        k = int(np.flatnonzero(topo["O"] == atom)[0])
        base = "O_u" if topo["o_is_urea"][k] else "O_w"
        return base + ("Zn" if znb[frame, k] else "")
    return {"N": "N_u"}.get(s, s)


def scan_frames(pos, topo, L, cut_w, cut_u):
    """Per frame: raw H hosts, Zn-bound O, and the three health flags."""
    nf = len(pos)
    H, O, Zn, heavy = topo["H"], topo["O"], topo["Zn"], topo["heavy"]
    cut = np.where(topo["o_is_urea"], cut_u, cut_w)
    zc = set(Zn.tolist()) | set(topo["C"].tolist())
    ua = np.array(sorted(topo["ref_c"]), dtype=int)
    uc = np.array([topo["ref_c"][a] for a in ua], dtype=int)
    host = np.empty((nf, len(H)), dtype=int)
    znb = np.zeros((nf, len(O)), dtype=bool)
    flags = {"HH": np.zeros(nf, bool), "host_Zn_or_C": np.zeros(nf, bool),
             "urea_break": np.zeros(nf, bool)}
    for f, x in enumerate(pos):
        host[f] = heavy[dist(x[H], x[heavy], L).argmin(1)]
        if len(Zn):
            znb[f] = dist(x[Zn], x[O], L).min(0) < cut
        dhh = dist(x[H], x[H], L)
        np.fill_diagonal(dhh, np.inf)
        flags["HH"][f] = dhh.min() < HH_MIN
        flags["host_Zn_or_C"][f] = any(a in zc for a in host[f])
        if len(ua):
            d = mic(x[ua] - x[uc], L)
            flags["urea_break"][f] = (np.sqrt((d * d).sum(1)) > UREA_BREAK).any()
    return host, znb, flags


def run_events(host, times, topo, znb, tau, meta):
    """All events of one run at one tau, with classes and donor restoration time."""
    ref = topo["ref_host"]
    ref_count = collections.Counter(ref.tolist())
    found, stable = [], np.empty_like(host)
    for j in range(host.shape[1]):
        ev, stable[:, j] = detect_events(host[:, j], times, ref[j], tau)
        found += [(s, j, d, a) for s, d, a in ev]
    rows = []
    for s, j, d, a in sorted(found):
        held = (stable[s:] == d).sum(1)
        back = np.flatnonzero(held[1:] >= ref_count.get(d, 0))
        restored = float(times[s + 1 + back[0]] - times[s]) if len(back) else None
        rows.append(dict(meta, t0_fs=float(times[s]), frame=int(s), H=int(topo["H"][j]),
                         donor=int(d), acceptor=int(a),
                         donor_class=host_class(d, s, topo, znb),
                         acceptor_class=host_class(a, s, topo, znb),
                         donor_restored_after_fs=restored,
                         censored=restored is None,
                         run_left_fs=float(times[-1] - times[s])))
    return rows


# ---------------------------------------------------------------- output
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_tsv(path, rows, cols):
    with open(path, "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join("" if r.get(c) is None else str(r.get(c)) for c in cols) + "\n")


def git_state(repo):
    head = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", repo, "status", "--porcelain"], text=True)
    return head, dirty.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="output dir (under runs/)")
    ap.add_argument("sets", nargs="+", help="set dirs (…/<T>/set-N)")
    args = ap.parse_args(argv)
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    head, dirty = git_state(repo)
    if dirty:
        sys.exit("refusing to run: the repo tree is not clean\n" + dirty)
    os.makedirs(args.out, exist_ok=False)

    runs = []
    for d in args.sets:
        d = os.path.abspath(os.path.expanduser(d))
        name, temp = os.path.basename(d), int(os.path.basename(os.path.dirname(d)))
        files = {k: os.path.join(d, k) for k in
                 ("PRODUCTION-pos-1.xyz", "PRODUCTION.out", "REFTRAJ-pos-1.xyz")}
        L = read_cell(files["PRODUCTION.out"])
        sym, steps, times, pos, info = read_xyz(files["PRODUCTION-pos-1.xyz"])
        topo = topology(sym, pos[0], L)
        lsym, _, _, lpos, linfo = read_xyz(files["REFTRAJ-pos-1.xyz"], by_step=False)
        if lsym != sym:
            raise ValueError("%s: REFTRAJ atom order differs from PRODUCTION" % d)
        lmatch = match_frames(lpos, pos, L)
        runs.append(dict(dir=d, name=name, T=temp, L=L, steps=steps, times=times, pos=pos,
                         info=info, topo=topo, lpos=lpos, linfo=linfo, lmatch=lmatch,
                         files=files))
        print("read %s/%s: %d frames, %.1f-%.1f fs, L = %.4f Å"
              % (temp, name, len(times), times[0], times[-1], L), flush=True)

    # Zn-O cutoffs from all frames of the 300 K runs
    cut = {}
    gr_rows = []
    for urea, key in ((False, "O_w"), (True, "O_u")):
        counts = None
        for r in runs:
            if r["T"] == 300:
                edges, c = zn_o_hist(r["pos"], r["topo"], r["L"], urea)
                counts = c if counts is None else counts + c
        if counts is None:
            sys.exit("no 300 K run given: the Zn-O cutoff needs them")
        rpk, rmin = first_minimum(edges, counts)
        cut[key] = {"r_peak": rpk, "r_min": rmin}
        gr_rows += [{"pair": "Zn-" + key, "r_lo": round(edges[i], 4), "count": int(counts[i])}
                    for i in range(len(counts))]
    print("Zn-O cutoffs:", json.dumps(cut), flush=True)

    summary, events = [], {t: [] for t in (TAU_MAIN,) + TAU_SENS}
    for r in runs:
        meta = {"T": r["T"], "run": r["name"]}
        host, znb, flags = scan_frames(r["pos"], r["topo"], r["L"],
                                       cut["O_w"]["r_min"], cut["O_u"]["r_min"])
        ref = r["topo"]["ref_host"]
        row = dict(meta, frames=len(r["times"]), time_first_fs=r["info"]["time_first_fs"],
                   time_last_fs=r["info"]["time_last_fs"],
                   repeated_steps_replaced=r["info"]["repeated_steps_replaced"],
                   gaps=r["info"]["gaps"], step_stride=r["info"]["step_stride"],
                   truncated_last_frame=r["info"]["truncated_last_frame"],
                   frames_transferred=int((host != ref).any(1).sum()),
                   flag_HH=int(flags["HH"].sum()),
                   flag_host_Zn_or_C=int(flags["host_Zn_or_C"].sum()),
                   flag_urea_break=int(flags["urea_break"].sum()))
        for tau in events:
            ev = run_events(host, r["times"], r["topo"], znb, tau, meta)
            events[tau] += ev
            row["events_%dfs" % tau] = len(ev)
        # labelled frames: REFTRAJ frames identified with PRODUCTION frames by coordinates
        m = r["lmatch"]
        lab = np.unique(m[m >= 0])
        miss = np.flatnonzero(m < 0)
        transferred = (host != ref).any(1)
        row.update(labelled_in_file=len(m), labelled_unique=len(lab),
                   labelled_unmatched=len(miss),
                   labelled_transferred=int(transferred[lab].sum()),
                   labelled_flag_HH=int(flags["HH"][lab].sum()),
                   labelled_flag_host_Zn_or_C=int(flags["host_Zn_or_C"][lab].sum()),
                   labelled_flag_urea_break=int(flags["urea_break"][lab].sum()))
        if len(miss):
            uhost, _, _ = scan_frames(r["lpos"][miss], r["topo"], r["L"],
                                      cut["O_w"]["r_min"], cut["O_u"]["r_min"])
            row["unmatched_transferred"] = int((uhost != ref).any(1).sum())
        write_tsv(os.path.join(args.out, "q0a_labelled_map_%s_%s.tsv" % (r["T"], r["name"])),
                  [{"reftraj_frame": i, "production_frame": int(p),
                    "production_step": int(r["steps"][p]) if p >= 0 else None}
                   for i, p in enumerate(m)],
                  ["reftraj_frame", "production_frame", "production_step"])
        summary.append(row)
        print("scanned %s/%s: events(100 fs) = %d" % (r["T"], r["name"], row["events_100fs"]),
              flush=True)

    scols = []
    for row in summary:
        scols += [k for k in row if k not in scols]
    write_tsv(os.path.join(args.out, "q0a_summary.tsv"), summary, scols)
    ecols = ["T", "run", "t0_fs", "frame", "H", "donor", "acceptor", "donor_class",
             "acceptor_class", "donor_restored_after_fs", "censored", "run_left_fs"]
    types = []
    for tau, ev in events.items():
        write_tsv(os.path.join(args.out, "q0a_events_%dfs.tsv" % tau), ev, ecols)
        c = collections.Counter((e["T"], e["donor_class"] + "->" + e["acceptor_class"])
                                for e in ev)
        types += [{"tau_fs": tau, "T": T, "type": k, "events": n}
                  for (T, k), n in sorted(c.items())]
    write_tsv(os.path.join(args.out, "q0a_types.tsv"), types, ["tau_fs", "T", "type", "events"])
    write_tsv(os.path.join(args.out, "q0a_zn_o_hist.tsv"), gr_rows, ["pair", "r_lo", "count"])
    meta = {"script": "analysis/phase0/q0a_audit.py", "commit": head,
            "date": datetime.datetime.now().isoformat(timespec="seconds"),
            "host": os.uname().nodename, "python": sys.version.split()[0],
            "numpy": np.__version__, "argv": sys.argv,
            "rule": "docs/phase0-event-audit.md, Part A (fixed 2026-12-01)",
            "parameters": {"tau_main_fs": TAU_MAIN, "tau_sens_fs": TAU_SENS, "hh_min": HH_MIN,
                           "urea_break": UREA_BREAK, "urea_topo": UREA_TOPO, "gr_bin": GR_BIN,
                           "gr_peak": GR_PEAK, "gr_search": GR_SEARCH, "gr_smooth": GR_SMOOTH},
            "zn_o_cutoffs": cut,
            "inputs": [{"path": p, "size": os.path.getsize(p), "sha256": sha256(p)}
                       for r in runs for p in r["files"].values()]}
    with open(os.path.join(args.out, "q0a_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=1)
    print("written to", args.out)


if __name__ == "__main__":
    main()
