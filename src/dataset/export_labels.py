#!/usr/bin/env python3
"""Export labelled frames to extxyz for MACE training on SDumont
(docs/dataset-umbrella-labels.md, Output; ADR-0102).

Input: one or more label set dirs (runs/labels/umbrella-v1, ...), each with frames.xyz,
manifest.tsv and selection.json (select_frames.py or select_legacy_extra.py), jobs/*/
(make_label_jobs.py, run) and label_map.tsv (label_map.py). The labels of a frame come from the
job dir and output row that label_map.tsv names.

Checks (any failure: nothing is written, exit 1):
  - selection.json sha256 of frames.xyz and manifest.tsv = the files now; manifest index
    1..n; frames.xyz comment "i = k" at position k;
  - label_map.tsv names this set's frames.xyz with its current sha256 and frame count, and
    its rows equal the map rebuilt now by label_map.build_map (which repeats the per-job
    checks: counts, step labels, positions = input frames, elements);
  - per frame: the row-th QS energy of REFTRAJ.out = the row-th .ener potential within
    1e-8 Ha (.ener prints 9 decimals); force block elements = the frame's;
  - cell: &CELL ABC identical in the REFTRAJ.inp of every job used; ANGLES, if given,
    90 90 90; PERIODIC, if given, XYZ; any other &CELL keyword fails;
  - one element order in every frame of every set.

Output with --out (a new dir; clean tree; commit recorded):
  <split>.xyz     extxyz (ASE convention), one file per split of the manifests (train,
                  test). Comment line: Lattice, Properties species:S:1:pos:R:3:<forces
                  key>:R:3, <energy key> (eV), pbc "T T T", config_type, label_set, frame,
                  the origin of the frame, job_id. Positions (A) from frames.xyz, i.e. the
                  input frames. Origin and config_type (KINDS below):
                    umbrella_<channel>  channel, delta0, split, step (umbrella MD step), window
                    legacy_<T>K         temp_K, run, split, snapshot, time_fs (AIMD run), as the
                                        legacy frames of build_dataset.py
  manifest.tsv    one row per exported frame: file, position in it, set, frame, origin ("-":
                  not a field of that kind), job dir, job ID, output row, energy (Ha).
  export.json     arguments, commit, units, constants, keys, cell, counts, sha256 of every
                  input file read and of every output.
  sha256sums.txt  the outputs, for `sha256sum -c sha256sums.txt` after the copy to SDumont.
Units: energy Hartree -> eV x 27.211386, forces Hartree/bohr -> eV/A x 51.422067: the
constants of the legacy conversion (~/zinco-ml/reftraj/aimd2dataset.py). No virial (the
labels carry no stress tensor, as the legacy labels).
Without --out: the checks and the report only.
Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/dataset/export_labels.py runs/labels/umbrella-v1 runs/labels/umbrella-v1b \\
      --out runs/labels/export-v1
"""
import argparse
import datetime
import json
import os
import re
import socket
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_labels import INDEX, QS, read_ener, read_forces, read_xyz  # noqa: E402
from label_map import COLUMNS, ERRORS, build_map, git_state  # noqa: E402
from select_frames import sha256  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# As in the legacy conversion (~/zinco-ml/reftraj/aimd2dataset.py).
# The legacy MACE files on SDumont have the same keys, but 27.2114 eV and 0.529177 A
# (docs/legacy-dataset.md): do not mix them with this export.
HARTREE_EV = 27.211386
HARTREE_BOHR_EV_A = 51.422067
DE_MAX = 1e-8  # Ha, REFTRAJ.out vs .ener energy of a frame
SPLITS = ("train", "test")
JOB_FILES = ("REFTRAJ.inp", "REFTRAJ.out", "REFTRAJ-1.ener", "REFTRAJ-frc-1.xyz")
SET_FILES = ("frames.xyz", "manifest.tsv", "selection.json", "label_map.tsv")
# config_type (filled with the first column) and origin columns of a set's manifest.tsv:
# select_frames.py, select_legacy_extra.py
KINDS = (("umbrella_%s", ("channel", "delta0", "split", "step", "window")),
         ("legacy_%sK", ("temp_K", "run", "split", "snapshot", "time_fs")))
ORIGIN = ("channel", "delta0", "temp_K", "run", "split", "step", "window", "snapshot", "time_fs")
MANIFEST = (("file", "position", "label_set", "frame") + ORIGIN
            + ("job_dir", "job_id", "row", "energy_Ha"))
KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
RESERVED = {"species", "pos", "lattice", "properties", "pbc", "config_type", "label_set",
            "frame", "job_id"} | {c.lower() for c in ORIGIN}
CELL = re.compile(r"&CELL\b(.*?)&END\s+CELL", re.S | re.I)


def read_cell(inp):
    """REFTRAJ.inp -> (a, b, c) strings of &CELL ABC (orthorhombic, periodic XYZ)."""
    with open(inp) as fh:
        bodies = CELL.findall(fh.read())
    if len(bodies) != 1:
        raise ValueError("%s: %d &CELL sections" % (inp, len(bodies)))
    abc = None
    for line in bodies[0].splitlines():
        s = line.split()
        if not s or s[0][0] in "#!":
            continue
        key = s[0].upper()
        if key == "ABC" and len(s) == 4:
            [float(x) for x in s[1:]]  # numbers only, no unit token
            abc = tuple(s[1:])
        elif key == "ANGLES" and [float(x) for x in s[1:]] == [90.0] * 3:
            pass
        elif key == "PERIODIC" and [x.upper() for x in s[1:]] == ["XYZ"]:
            pass
        else:
            raise ValueError("%s: &CELL line not handled: %s" % (inp, line.strip()))
    if abc is None:
        raise ValueError("%s: no ABC in &CELL" % inp)
    return abc


def read_map(path):
    """label_map.tsv -> (rows, (source path, sha256, frames))."""
    header, rows, cols = [], [], None
    with open(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if line.startswith("#"):
                header.append(line[1:].split())
            elif cols is None:
                cols = tuple(line.split("\t"))
            elif line:
                f, d, j, r, s = line.split("\t")
                rows.append((int(f), d, j, int(r), int(s)))
    if cols != COLUMNS:
        raise ValueError("%s: columns %s" % (path, cols))
    src = [h for h in header if h and h[0] == "source"]
    if len(src) != 1 or len(src[0]) != 6 or src[0][2] != "sha256" or src[0][4] != "frames":
        raise ValueError("%s: no 'source <path> sha256 <sha> frames <n>' line" % path)
    return rows, (src[0][1], src[0][3], int(src[0][5]))


def read_manifest(path):
    """manifest.tsv of a set -> (its entry of KINDS, list of dicts, one per frame)."""
    with open(path) as fh:
        lines = [l.rstrip("\n").split("\t") for l in fh if l.strip()]
    cols = lines[0]
    kinds = [k for k in KINDS if {"index"}.union(k[1]) <= set(cols)]
    if len(kinds) != 1:
        raise ValueError("%s: columns of %d known kinds (KINDS): %s"
                         % (path, len(kinds), " ".join(cols)))
    bad = [k + 2 for k, l in enumerate(lines[1:]) if len(l) != len(cols)]
    if bad:
        raise ValueError("%s: line %d has %d fields, not %d"
                         % (path, bad[0], len(lines[bad[0] - 1]), len(cols)))
    return kinds[0], [dict(zip(cols, l)) for l in lines[1:]]


def rel(path):
    """Repo-relative if inside the repo, else unchanged."""
    p = os.path.abspath(path)
    return os.path.relpath(p, REPO) if p.startswith(REPO + os.sep) else path


def plain(value, what):
    """A key=value value written unquoted: no whitespace, no quotes, no '='."""
    if not value or re.search(r"[\s\"'=]", value):
        raise ValueError("%s %r cannot be written unquoted" % (what, value))
    return value


def load_set(setdir, name, cells):
    """One label set -> (records, inputs). cells: {job: (a, b, c)}, filled here."""
    path = {f: os.path.join(setdir, f) for f in SET_FILES}
    sha = {f: sha256(p) for f, p in path.items()}
    with open(path["selection.json"]) as fh:
        sel = json.load(fh)
    for f in ("frames.xyz", "manifest.tsv"):
        if sel["files"][f] != sha[f]:
            raise ValueError("%s: sha256 differs from selection.json" % f)

    maprows, (spath, ssha, sn) = read_map(path["label_map.tsv"])
    real = os.path.realpath(path["frames.xyz"])
    if os.path.realpath(spath) != real or ssha != sha["frames.xyz"]:
        raise ValueError("label_map.tsv source is not the current frames.xyz (path or sha256)")
    rows, _, errs, (btraj, _, bn) = build_map(setdir)
    if errs:
        raise ValueError("map rebuilt now: " + "; ".join(errs))
    if os.path.realpath(btraj) != real:
        raise ValueError("the jobs read %s, not this set's frames.xyz" % btraj)
    if rows != maprows:
        k = next((i for i in range(min(len(rows), len(maprows))) if rows[i] != maprows[i]),
                 min(len(rows), len(maprows)))
        raise ValueError("label_map.tsv differs from the map rebuilt now, from its data row %d"
                         % (k + 1))

    src = read_xyz(path["frames.xyz"])
    if not (len(src) == sn == bn):
        raise ValueError("frames.xyz %d frames, label_map.tsv %d, jobs %d" % (len(src), sn, bn))
    for k, (comment, _) in src.items():
        m = INDEX.search(comment)
        if not m or int(m.group(1)) != k:
            raise ValueError("frames.xyz frame %d: comment %r is not 'i = %d'" % (k, comment, k))
    (config, cols), man = read_manifest(path["manifest.tsv"])
    if [int(r["index"]) for r in man] != list(range(1, len(src) + 1)):
        raise ValueError("manifest index is not 1..%d" % len(src))

    jobs, records = {}, []
    for f, jdir, jid, row, _ in rows:
        if jdir not in jobs:
            d = os.path.join(setdir, jdir)
            with open(os.path.join(d, "REFTRAJ.out")) as fh:
                qs = [float(x) for x in QS.findall(fh.read())]
            jobs[jdir] = {"qs": qs, "ener": read_ener(os.path.join(d, "REFTRAJ-1.ener")),
                          "frc": read_forces(os.path.join(d, "REFTRAJ-frc-1.xyz")),
                          "sha": {x: sha256(os.path.join(d, x)) for x in JOB_FILES}}
            cells["%s/%s" % (name, jdir)] = read_cell(os.path.join(d, "REFTRAJ.inp"))
        j = jobs[jdir]
        e_out, e_ener = j["qs"][row - 1], j["ener"][row - 1][1]
        if abs(e_out - e_ener) > DE_MAX:
            raise ValueError("frame %d (%s row %d): REFTRAJ.out energy %.9f, .ener %.9f"
                             % (f, jdir, row, e_out, e_ener))
        atoms, forces = src[f][1], j["frc"][row - 1]
        if [a[0] for a in forces] != [a[0] for a in atoms]:
            raise ValueError("frame %d (%s row %d): force block elements differ" % (f, jdir, row))
        m = man[f - 1]
        if m["split"] not in SPLITS:
            raise ValueError("frame %d: split %r not in %s" % (f, m["split"], SPLITS))
        records.append({
            "set": name, "frame": f, "split": m["split"], "config_type": config % m[cols[0]],
            "origin": {c: plain(rel(m[c]) if c == "window" else m[c], c) for c in cols},
            "job_dir": jdir, "job_id": plain(jid, "job ID"), "row": row,
            "energy_ha": e_out, "atoms": atoms, "forces": forces})
    inputs = {"setdir": rel(setdir), "files": sha,
              "jobs": {d: jobs[d]["sha"] for d in sorted(jobs)}}
    return records, inputs


def collect(setdirs):
    """-> (records, cell, inputs, errors); records in set order, then frame order."""
    names = [os.path.basename(os.path.normpath(s)) for s in setdirs]
    if len(set(names)) != len(names):
        raise ValueError("label set names repeat: %s" % " ".join(names))
    records, inputs, cells, errors = [], {}, {}, []
    for setdir, name in zip(setdirs, names):
        try:
            recs, inp = load_set(setdir, plain(name, "label set name"), cells)
        except ERRORS as e:
            errors.append("%s: %s: %s" % (name, type(e).__name__, e))
            continue
        records += recs
        inputs[name] = inp
    distinct = sorted(set(cells.values()))
    if len(distinct) > 1:
        errors.append("cells differ: " + "; ".join(
            "%s in %s" % (" ".join(c), ", ".join(sorted(k for k, v in cells.items() if v == c)))
            for c in distinct))
    orders = {tuple(a[0] for a in r["atoms"]) for r in records}
    if len(orders) > 1:
        errors.append("element order differs between frames (%d orders)" % len(orders))
    return records, (distinct[0] if len(distinct) == 1 else None), inputs, errors


def comment_line(r, cell, ekey, fkey):
    lattice = "%s 0.0 0.0 0.0 %s 0.0 0.0 0.0 %s" % cell
    return ('Lattice="%s" Properties=species:S:1:pos:R:3:%s:R:3 %s=%.10f pbc="T T T" '
            'config_type=%s label_set=%s frame=%d %s job_id=%s'
            % (lattice, fkey, ekey, r["energy_ha"] * HARTREE_EV, r["config_type"], r["set"],
               r["frame"], " ".join("%s=%s" % (c, r["origin"][c]) for c in ORIGIN
                                    if c in r["origin"]), r["job_id"]))


def write_export(out, records, cell, ekey, fkey):
    """Write <split>.xyz and manifest.tsv to the new dir out. -> {file: sha256}."""
    os.makedirs(out)
    man = []
    for split in SPLITS:
        recs = [r for r in records if r["split"] == split]
        if not recs:
            continue
        fn = split + ".xyz"
        with open(os.path.join(out, fn), "w") as fh:
            for k, r in enumerate(recs, start=1):
                fh.write("%d\n%s\n" % (len(r["atoms"]), comment_line(r, cell, ekey, fkey)))
                for (el, x, y, z), (_, fx, fy, fz) in zip(r["atoms"], r["forces"]):
                    fh.write("%-2s %16.10f %16.10f %16.10f %16.10f %16.10f %16.10f\n"
                             % (el, x, y, z, fx * HARTREE_BOHR_EV_A, fy * HARTREE_BOHR_EV_A,
                                fz * HARTREE_BOHR_EV_A))
                man.append((fn, k, r["set"], r["frame"])
                           + tuple(r["origin"].get(c, "-") for c in ORIGIN)
                           + (r["job_dir"], r["job_id"], r["row"], "%.15f" % r["energy_ha"]))
    with open(os.path.join(out, "manifest.tsv"), "w") as fh:
        fh.write("\t".join(MANIFEST) + "\n")
        fh.writelines("\t".join(str(v) for v in m) + "\n" for m in man)
    return {f: sha256(os.path.join(out, f)) for f in sorted(os.listdir(out))}


def counts(records):
    """-> {set: {split: {config_type: n}}}."""
    c = {}
    for r in records:
        s = c.setdefault(r["set"], {}).setdefault(r["split"], {})
        s[r["config_type"]] = s.get(r["config_type"], 0) + 1
    return c


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("setdirs", nargs="+", help="label set dirs, e.g. runs/labels/umbrella-v1")
    ap.add_argument("--out", help="write the export here (a new dir; needs a clean tree)")
    ap.add_argument("--energy-key", default="energy", help="extxyz energy key (default energy)")
    ap.add_argument("--forces-key", default="forces", help="extxyz forces key (default forces)")
    a = ap.parse_args(argv)
    keys = (a.energy_key, a.forces_key)
    if (any(not KEY.match(k) or k.lower() in RESERVED for k in keys)
            or a.energy_key.lower() == a.forces_key.lower()):
        print("refusing: keys %s %s (need two distinct names, not reserved)" % keys,
              file=sys.stderr)
        return 1
    commit = None
    if a.out:
        if os.path.exists(a.out):
            print("refusing: %s exists" % a.out, file=sys.stderr)
            return 1
        commit, dirty = git_state()
        if dirty:
            print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
            return 1
    try:
        records, cell, inputs, errors = collect(a.setdirs)
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    c = counts(records)
    for name in sorted(c):
        for split in SPLITS:
            if split in c[name]:
                print("%s %s: %s" % (name, split, ", ".join(
                    "%s %d" % (ct, n) for ct, n in sorted(c[name][split].items()))))
    print("frames %d, atoms per frame %s, cell %s A"
          % (len(records), len(records[0]["atoms"]) if records else "none",
             " ".join(cell) if cell else "none"))
    for e in errors:
        print("FAIL " + e)
    if errors or not records:
        return 1
    if a.out:
        files = write_export(a.out, records, cell, a.energy_key, a.forces_key)
        elements = {}
        for el, _, _, _ in records[0]["atoms"]:
            elements[el] = elements.get(el, 0) + 1
        info = {"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
                "commit": commit, "date": datetime.datetime.now().isoformat(timespec="seconds"),
                "host": socket.gethostname(),
                "units": {"energy": "eV", "forces": "eV/A", "positions": "A"},
                "constants": {"hartree_eV": HARTREE_EV,
                              "hartree_per_bohr_eV_per_A": HARTREE_BOHR_EV_A,
                              "source": "~/zinco-ml/reftraj/aimd2dataset.py"},
                "keys": {"energy": a.energy_key, "forces": a.forces_key},
                "cell_A": list(cell), "pbc": [True, True, True],
                "n_atoms": len(records[0]["atoms"]), "elements": elements,
                "counts": c, "inputs": inputs, "files": files}
        with open(os.path.join(a.out, "export.json"), "w") as fh:
            json.dump(info, fh, indent=1, sort_keys=True)
            fh.write("\n")
        files["export.json"] = sha256(os.path.join(a.out, "export.json"))
        with open(os.path.join(a.out, "sha256sums.txt"), "w") as fh:
            fh.writelines("%s  %s\n" % (files[f], f) for f in sorted(files))
        print("wrote %s: %s" % (a.out, ", ".join(sorted(files) + ["sha256sums.txt"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
