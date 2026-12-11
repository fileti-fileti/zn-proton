#!/usr/bin/env python3
"""Part B clusters: cut one cluster per channel from its 9 frames (docs/phase0-event-audit.md,
Part B, Frames and systems; amended 2026-12-11).

Rule (atoms chosen in the channel's δ = -0.7 frame, the same atoms in all 9 frames): the Zn
bonded to the donor water with its first shell (Zn-O < 2.47 Å for water, < 2.69 Å for urea
O, Zn-Cl < 2.95 Å), the acceptor (E1 urea, E2 water, E3 Cl-; if it is bound to a Zn, that
Zn with its first shell, same cutoffs), and every whole molecule or ion with an atom within
3.0 Å of O_D, H or the acceptor atom. Charge = 2 n_Zn - n_Cl; singlet; non-periodic.

Units (whole molecules or ions) come from the δ = -0.7 frame, minimum image: each H joins
its nearest O/N/C (at most 1.3 Å); C-N < 1.7 Å and C-O < 1.6 Å join heavy atoms; Zn and Cl
are single ions. Every unit must be urea (C N2 O H4), water (O H2), Cl or Zn, else the cut
stops. "Bound to Zn" uses the shell cutoffs above, minimum image, strict "<".

Geometry: each unit is placed next to the atom that brought it in (minimum image), and its
atoms next to its contact atom, so the cluster is whole across the cell boundary.
Checks per frame: every pair of cluster atoms closer than L/2 in the cluster, or within
4.0 Å in the periodic frame, keeps its minimum-image distance, and no pair is closer in the
cluster than its minimum image (1e-8 Å); δ from the cluster equals the frame's δ; even
electron count. A Zn brought in only by the 3.0 Å rule (without its shell) is reported.
Output (a new dir; clean tree; commit recorded): <channel>.xyz (9 frames),
<channel>_atoms.tsv, clusters.json.

Usage (analysis env), from the repo root:
  python -I analysis/phase0/partb_clusters.py --frames runs/phase0/partB/frames \
      --out runs/phase0/partB/clusters
"""
import argparse
import collections
import datetime
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import partb_frames as pb  # noqa: E402
import umbrella_check as uc  # noqa: E402

REPO = uc.REPO
SHELL = {"water": 2.47, "urea": 2.69, "Cl": 2.95}      # Å, Zn-O(water), Zn-O(urea), Zn-Cl
NEAR = 3.0                                              # Å, from O_D, H or the acceptor atom
H_MAX = 1.3                                             # Å, H to its nearest O/N/C
HEAVY = {("C", "N"): 1.7, ("C", "O"): 1.6}              # Å, bonds that join heavy atoms
TYPES = {(("C", 1), ("H", 4), ("N", 2), ("O", 1)): "urea", (("H", 2), ("O", 1)): "water",
         (("Cl", 1),): "Cl", (("Zn", 1),): "Zn"}
Z = {"H": 1, "C": 6, "N": 7, "O": 8, "Cl": 17, "Zn": 30}
TOL_PAIR = 1e-8
SHORT = 4.0                                             # Å, pairs that must keep their distance
TOL_DELTA = 5.1e-7
ATOMS_COLS = ("cluster_index", "atom", "element", "unit", "unit_type", "reason")


def mic(d, L):
    return d - L * np.round(d / L)


def dist_to(x, i, L):
    """Minimum-image distances from atom i to every atom."""
    return np.sqrt((mic(x - x[i], L) ** 2).sum(-1))


def units(sym, x, L):
    """-> (unit index per atom, [(type, sorted atoms)]); ValueError on an unknown unit."""
    n = len(sym)
    root = list(range(n))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    def join(i, j):
        root[find(i)] = find(j)

    heavy = np.array([i for i, s in enumerate(sym) if s in ("C", "N", "O")])
    for i, s in enumerate(sym):
        if s == "H":
            d = np.sqrt((mic(x[heavy] - x[i], L) ** 2).sum(-1))
            k = int(np.argmin(d))
            if d[k] > H_MAX:
                raise ValueError("H %d: nearest O/N/C at %.2f A" % (i, d[k]))
            join(i, int(heavy[k]))
    for c in (i for i, s in enumerate(sym) if s == "C"):
        d = dist_to(x, c, L)
        for j in heavy:
            cut = HEAVY.get((sym[c], sym[j]))
            if cut is not None and d[j] < cut:
                join(c, int(j))
    groups = collections.OrderedDict()
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    unit_of, out = [0] * n, []
    for atoms in groups.values():
        key = tuple(sorted(collections.Counter(sym[a] for a in atoms).items()))
        if key not in TYPES:
            raise ValueError("unit %s of atoms %s is not urea, water, Cl or Zn" % (key, atoms[:6]))
        for a in atoms:
            unit_of[a] = len(out)
        out.append((TYPES[key], sorted(atoms)))
    return unit_of, out


def bound_to_zn(sym, x, L, unit_of, us, atom):
    """Zn atoms bound to an O or Cl atom (shell cutoffs)."""
    t = "Cl" if sym[atom] == "Cl" else us[unit_of[atom]][0]
    if t not in SHELL:
        return []
    d = dist_to(x, atom, L)
    return [i for i, s in enumerate(sym) if s == "Zn" and d[i] < SHELL[t]]


def shell(sym, x, L, unit_of, us, zn):
    """First shell of a Zn -> [(unit, contact atom)]."""
    d = dist_to(x, zn, L)
    out = []
    for i, s in enumerate(sym):
        if s == "O":
            cut = SHELL.get(us[unit_of[i]][0])
        elif s == "Cl":
            cut = SHELL["Cl"]
        else:
            continue
        if cut is not None and d[i] < cut:
            out.append((unit_of[i], i))
    return out


def choose(sym, x, L, D, H, A):
    """Units of the cluster in the δ = -0.7 frame.

    -> (OrderedDict unit -> (reason, parent atom, contact atom), unit types, notes).
    """
    unit_of, us = units(sym, x, L)
    if sym[D] != "O" or us[unit_of[D]][0] != "water" or unit_of[H] != unit_of[D]:
        raise ValueError("donor %d / H %d are not one water molecule" % (D, H))
    chosen, notes = collections.OrderedDict(), []

    def add(u, reason, parent, contact):
        if u not in chosen:
            chosen[u] = (reason, parent, contact)

    zd = bound_to_zn(sym, x, L, unit_of, us, D)
    if len(zd) != 1:
        raise ValueError("donor water bound to %d Zn" % len(zd))
    add(unit_of[D], "donor", None, D)
    add(unit_of[zd[0]], "Zn_D", D, zd[0])
    for u, c in shell(sym, x, L, unit_of, us, zd[0]):
        add(u, "Zn_D shell", zd[0], c)
    add(unit_of[A], "acceptor", H, A)
    za = [z for z in bound_to_zn(sym, x, L, unit_of, us, A) if z != zd[0]]
    for z in za:
        add(unit_of[z], "Zn_A", A, z)
        for u, c in shell(sym, x, L, unit_of, us, z):
            add(u, "Zn_A shell", z, c)
    for key, name in ((D, "O_D"), (H, "H"), (A, "acceptor atom")):
        d = dist_to(x, key, L)
        for i in np.nonzero(d < NEAR)[0]:
            add(unit_of[int(i)], "within 3.0 A of %s" % name, key, int(i))
    for u, (reason, _, c) in chosen.items():
        if us[u][0] == "Zn" and not reason.startswith("Zn_"):
            notes.append("Zn %d in the cluster without its shell (%s)" % (c, reason))
    return chosen, us, notes, zd[0], za


def place(x, L, chosen, us):
    """Unwrapped positions {atom: xyz} for one frame, by the parent/contact tree."""
    pos = {}
    for u, (_, parent, contact) in chosen.items():
        pos[contact] = (x[contact].copy() if parent is None
                        else pos[parent] + mic(x[contact] - x[parent], L))
        for a in us[u][1]:
            if a != contact:
                pos[a] = pos[contact] + mic(x[a] - x[contact], L)
    return pos


def cut_channel(frames):
    """frames: pb.read_frames output of one channel -> dict with the cluster and its checks."""
    ref = [f for f in frames if f[0]["grid"] == "-0.70"]
    if len(ref) != 1:
        raise ValueError("%d frames with grid -0.70" % len(ref))
    kv0, sym, x0 = ref[0]
    L = float(kv0["cell"])
    D, H, A = int(kv0["donor"]), int(kv0["H"]), int(kv0["acceptor"])
    chosen, us, notes, zd, za = choose(sym, x0, L, D, H, A)
    atoms = sorted(a for u in chosen for a in us[u][1])
    els = [sym[a] for a in atoms]
    n_zn, n_cl = els.count("Zn"), els.count("Cl")
    charge = 2 * n_zn - n_cl
    electrons = sum(Z[e] for e in els) - charge
    if electrons % 2:
        raise ValueError("odd electron count %d: no singlet" % electrons)
    out_frames, extent, far = [], 0.0, 0
    for kv, s, x in frames:
        if s != sym:
            raise ValueError("frame %s: elements differ from the -0.70 frame" % kv["grid"])
        pos = place(x, L, chosen, us)
        p = np.array([pos[a] for a in atoms])
        d_un = np.sqrt(((p[:, None] - p[None]) ** 2).sum(-1))
        d_mic = np.sqrt((mic(x[atoms][:, None] - x[atoms][None], L) ** 2).sum(-1))
        near = d_un < L / 2
        short = d_mic <= SHORT          # bonds, shells and 3.0 Å contacts must stay short
        bad = float(np.abs(d_un - d_mic)[near | short].max())
        if bad > TOL_PAIR or float((d_mic - d_un).max()) > TOL_PAIR:
            raise ValueError("frame %s: unwrapped vs minimum-image distance %.1e A"
                             % (kv["grid"], bad))
        far = max(far, int((~near).sum() // 2))
        extent = max(extent, float(d_un.max()))
        dl = (np.linalg.norm(pos[H] - pos[D]) - np.linalg.norm(pos[H] - pos[A]))
        if abs(dl - float(kv["delta"])) > TOL_DELTA:
            raise ValueError("frame %s: δ %.6f from the cluster, %s in the frame"
                             % (kv["grid"], dl, kv["delta"]))
        out_frames.append((kv, p, dl))
    counts = collections.Counter(us[u][0] for u in range(len(us)))
    in_cluster = collections.Counter(us[u][0] for u in chosen)
    unit_of = {a: u for u in chosen for a in us[u][1]}
    table = [(k + 1, a, sym[a], unit_of[a], us[unit_of[a]][0], chosen[unit_of[a]][0])
             for k, a in enumerate(atoms)]
    return {"channel": kv0["channel"], "atoms": atoms, "elements": els, "charge": charge,
            "multiplicity": 1, "electrons": electrons, "frames": out_frames,
            "extent_A": extent, "pairs_beyond_half_cell": far, "cell_A": L,
            "units_in_frame": dict(counts), "units_in_cluster": dict(in_cluster),
            "zn_donor": zd, "zn_acceptor": za, "notes": notes, "table": table,
            "donor": D, "H": H, "acceptor": A}


def write_channel(out, c):
    files = []
    path = os.path.join(out, "%s.xyz" % c["channel"])
    with open(path, "w") as fh:
        for kv, p, dl in c["frames"]:
            fh.write("%d\nchannel=%s grid=%s window=%s step=%s delta=%.6f charge=%d "
                     "multiplicity=1 unwrapped=1\n"
                     % (len(c["atoms"]), c["channel"], kv["grid"], kv["window"], kv["step"], dl,
                        c["charge"]))
            fh.writelines("%s %.10f %.10f %.10f\n" % ((e,) + tuple(r))
                          for e, r in zip(c["elements"], p))
    files.append(path)
    path = os.path.join(out, "%s_atoms.tsv" % c["channel"])
    with open(path, "w") as fh:
        fh.write("\t".join(ATOMS_COLS) + "\n")
        fh.writelines("\t".join(str(v) for v in r) + "\n" for r in c["table"])
    files.append(path)
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--frames", required=True, help="partb_frames.py output dir")
    ap.add_argument("--out", required=True, help="output dir (must not exist)")
    ap.add_argument("--channels", default="E1,E2,E3")
    a = ap.parse_args(argv)
    head, dirty = uc.git_state()
    if dirty:
        print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
        return 1
    if os.path.exists(a.out):
        print("refusing: %s exists" % a.out, file=sys.stderr)
        return 1
    results = []
    try:
        for ch in a.channels.split(","):
            results.append(cut_channel(pb.read_frames(os.path.join(a.frames, ch + ".xyz"))))
    except (OSError, ValueError, KeyError, IndexError) as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    os.makedirs(a.out)
    files, summary = [], {}
    for c in results:
        files += write_channel(a.out, c)
        comp = collections.Counter(c["elements"])
        print("%s: %d atoms (%s), charge %+d, %d electrons, units %s; Zn_D %d, Zn_A %s; "
              "extent %.2f A, pairs beyond L/2 %d"
              % (c["channel"], len(c["atoms"]),
                 " ".join("%s%d" % kv for kv in sorted(comp.items())),
                 c["charge"], c["electrons"], c["units_in_cluster"], c["zn_donor"],
                 c["zn_acceptor"], c["extent_A"], c["pairs_beyond_half_cell"]))
        print("   units in the frame: %s" % c["units_in_frame"])
        for n in c["notes"]:
            print("   note: " + n)
        summary[c["channel"]] = {k: c[k] for k in (
            "charge", "multiplicity", "electrons", "extent_A", "pairs_beyond_half_cell",
            "units_in_frame", "units_in_cluster", "zn_donor", "zn_acceptor", "notes",
            "donor", "H", "acceptor", "cell_A")}
        summary[c["channel"]]["natoms"] = len(c["atoms"])
        summary[c["channel"]]["composition"] = dict(comp)
    frames_json = os.path.join(a.frames, "selection.json")
    with open(frames_json) as fh:
        sel = json.load(fh)
    with open(os.path.join(a.out, "clusters.json"), "w") as fh:
        json.dump({"script": os.path.relpath(os.path.abspath(__file__), REPO), "commit": head,
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "argv": sys.argv, "shell_A": SHELL, "near_A": NEAR, "h_max_A": H_MAX,
                   "heavy_bonds_A": {"-".join(k): v for k, v in HEAVY.items()},
                   "frames_dir": os.path.relpath(os.path.abspath(a.frames), REPO),
                   "frames_commit": sel.get("commit"), "frames_sha256": sel.get("sha256"),
                   "channels": summary,
                   "sha256": {os.path.basename(f): pb.sha256(f) for f in files}}, fh, indent=1)
    print("wrote %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
