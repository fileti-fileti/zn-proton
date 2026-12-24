#!/usr/bin/env python3
"""Cut the whole water molecules out of one frame of a Part B cluster, as cluster files that
make_cluster_job.py reads (pB-T6, journal 2026-12-24).

From <clusters>/<CHANNEL>.xyz and <CHANNEL>_atoms.tsv (partb_clusters.py), the frame at
--grid: every unit of type water becomes <out>/<CHANNEL>w<unit>.xyz, one frame, with the
source comment keys (window, step, delta, unwrapped), channel=<CHANNEL>w<unit>, charge=0,
multiplicity=1, source=<CHANNEL>, unit=<unit>. Checks: each water is O + 2 H, element by
element as in the atoms table, with both O-H shorter than h_max_A of clusters.json.
<out>/waters.json records the commit, argv, sha256 of the inputs and outputs, and per water
its frame atoms, role (the table's reason column) and O-H distances.

Standard library only (Python >= 3.6). From the repo root, on a clean tree:
  python3 -I src/partb/cut_waters.py --clusters runs/phase0/partB/clusters \
      --channel E3 --grid -0.70 --out runs/phase0/partB/fragments/E3-waters
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_cluster_job as mk  # noqa: E402


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def read_table(path):
    """<CHANNEL>_atoms.tsv -> [dict per row], in cluster_index order."""
    with open(path) as fh:
        head = fh.readline().rstrip("\n").split("\t")
        rows = [dict(zip(head, line.rstrip("\n").split("\t"))) for line in fh if line.strip()]
    for k, r in enumerate(rows, 1):
        if int(r["cluster_index"]) != k:
            raise ValueError("%s: row %d has cluster_index %s" % (path, k, r["cluster_index"]))
    return rows


def waters(clusters, channel, grid):
    """-> (source comment dict, [water dict]); ValueError on any failed check."""
    with open(os.path.join(clusters, "clusters.json")) as fh:
        h_max = float(json.load(fh)["h_max_A"])
    rows = read_table(os.path.join(clusters, channel + "_atoms.tsv"))
    hit = [f for f in mk.read_frames(os.path.join(clusters, channel + ".xyz"))
           if abs(float(f[0]["grid"]) - float(grid)) < 1e-9]
    if len(hit) != 1:
        raise ValueError("%s.xyz: %d frames with grid %s" % (channel, len(hit), grid))
    kv, atoms = hit[0]
    if len(atoms) != len(rows):
        raise ValueError("%d atoms in the frame, %d rows in the table" % (len(atoms), len(rows)))
    units = {}
    for r, a in zip(rows, atoms):
        if r["element"] != a[0]:
            raise ValueError("cluster atom %s: %s in the table, %s in the frame"
                             % (r["cluster_index"], r["element"], a[0]))
        if r["unit_type"] == "water":
            units.setdefault(int(r["unit"]), []).append((r, a))
    if not units:
        raise ValueError("no water in %s grid %s" % (channel, grid))
    out = []
    for unit in sorted(units):
        mol = units[unit]
        els = sorted(a[0] for _, a in mol)
        if els != ["H", "H", "O"]:
            raise ValueError("water unit %d is %s, not O + 2 H" % (unit, "".join(els)))
        o = [a for _, a in mol if a[0] == "O"][0]
        oh = [math.sqrt(sum((a[i] - o[i]) ** 2 for i in (1, 2, 3)))
              for _, a in mol if a[0] == "H"]
        if max(oh) >= h_max:
            raise ValueError("water unit %d: O-H %.3f A >= h_max_A %.2f" % (unit, max(oh), h_max))
        roles = sorted({r["reason"] for r, _ in mol})
        out.append({"unit": unit, "channel": "%sw%d" % (channel, unit),
                    "frame_atoms": [int(r["atom"]) for r, _ in mol],
                    "cluster_index": [int(r["cluster_index"]) for r, _ in mol],
                    "role": "; ".join(roles), "OH_A": [round(d, 4) for d in oh],
                    "atoms": [a for _, a in mol]})
    return kv, out


def write(clusters, channel, grid, out, commit, argv):
    kv, mols = waters(clusters, channel, grid)
    os.makedirs(out)
    meta = []
    for m in mols:
        c = dict(kv)
        c.update(channel=m["channel"], charge="0", multiplicity="1", source=channel,
                 unit=str(m["unit"]))
        name = m["channel"] + ".xyz"
        with open(os.path.join(out, name), "w") as fh:
            fh.write("%d\n%s\n" % (len(m["atoms"]), " ".join("%s=%s" % i for i in c.items())))
            fh.writelines("%s %.10f %.10f %.10f\n" % a for a in m["atoms"])
        meta.append({k: v for k, v in m.items() if k != "atoms"})
    src = {n: sha256(os.path.join(clusters, n))
           for n in ("clusters.json", channel + ".xyz", channel + "_atoms.tsv")}
    rec = {"script": "src/partb/cut_waters.py", "commit": commit, "argv": argv,
           "date": datetime.datetime.now().isoformat(timespec="seconds"),
           "clusters": os.path.abspath(clusters), "channel": channel, "grid": float(grid),
           "source_comment": kv, "source_sha256": src, "waters": meta,
           "sha256": {m["channel"] + ".xyz": sha256(os.path.join(out, m["channel"] + ".xyz"))
                      for m in mols}}
    with open(os.path.join(out, "waters.json"), "w") as fh:
        json.dump(rec, fh, indent=1)
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--clusters", required=True, help="partb_clusters.py output dir")
    ap.add_argument("--channel", required=True, help="E1, E2 or E3")
    ap.add_argument("--grid", required=True, help="grid value of the frame, e.g. -0.70")
    ap.add_argument("--out", required=True, help="output dir (must not exist)")
    a = ap.parse_args(argv)
    commit, dirty = mk.git_state()
    if dirty:
        print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
        return 1
    if os.path.exists(a.out):
        print("refusing: %s exists" % a.out, file=sys.stderr)
        return 1
    try:
        rec = write(a.clusters, a.channel, a.grid, a.out, commit, sys.argv)
    except (OSError, ValueError, KeyError) as e:
        print("FAIL %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return 1
    for m in rec["waters"]:
        print("%s: frame atoms %s, %s, O-H %s A"
              % (m["channel"], m["frame_atoms"], m["role"], m["OH_A"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
