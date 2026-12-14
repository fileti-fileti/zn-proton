#!/usr/bin/env python3
"""Summarise a Part B job dir of CP2K single points into <dir>/summary.tsv (proposal D,
journal 2026-12-13; owner, 2026-12-14: pB-T2b included).

One row per input of submit.sh (`for inp in ...`), in run order:
  input        input file name
  status       ended (PROGRAM ENDED) | abort (ABORT in the output) | incomplete | not_run (no .out)
  exit, wall_s from commit_at_start.txt ("<inp> exit <rc> wall <s> s"); empty if absent
  scf          converged | not_converged (NOT converged / FAILED to converge) | unknown
  energy_Ha    last "ENERGY| Total FORCE_EVAL" value, verbatim (CP2K may print ****)
  peak_mem_MiB largest "MEMORY| Estimated peak process memory [MiB]"
  grid_points  finest PW grid along axis 1 (first "PW_GRID| Bounds 1 ... Points:")
  ranks        "GLOBAL| Total number of message passing processes"
  out_bytes, out_sha256  of the .out, which stays in runs/ (files over 1 MiB never enter git)
The values are copied from the files; nothing is computed from them. Refuses to overwrite
an existing summary.tsv unless --force.

Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/partb/read_tests.py runs/phase0/partB/tests/T1 runs/phase0/partB/tests/T2
"""
import argparse
import hashlib
import os
import re
import sys

COLUMNS = ("input", "status", "exit", "wall_s", "scf", "energy_Ha", "peak_mem_MiB",
           "grid_points", "ranks", "out_bytes", "out_sha256")
FOR_RE = re.compile(r"^for inp in (.+); do$", re.M)
EXIT_RE = re.compile(r"^\S+ \S+ (\S+\.inp) exit (\d+) wall (\d+) s$", re.M)
ENERGY_RE = re.compile(r"ENERGY\| Total FORCE_EVAL \( QS \) energy \[a\.u\.\]:\s+(\S+)")
MEM_RE = re.compile(r"MEMORY\| Estimated peak process memory \[MiB\]\s+(\d+)")
GRID_RE = re.compile(r"PW_GRID\|\s+Bounds\s+1\s+-?\d+\s+-?\d+\s+Points:\s+(\d+)")
RANKS_RE = re.compile(r"GLOBAL\| Total number of message passing processes\s+(\d+)")


def inputs_of(job_dir):
    with open(os.path.join(job_dir, "submit.sh")) as fh:
        m = FOR_RE.findall(fh.read())
    if len(m) != 1:
        raise ValueError("%s/submit.sh: %d 'for inp in' lines" % (job_dir, len(m)))
    return m[0].split()


def exits_of(job_dir):
    """-> {input: (exit, wall_s)}; the last line wins if an input ran twice."""
    path = os.path.join(job_dir, "commit_at_start.txt")
    if not os.path.exists(path):
        return {}
    with open(path) as fh:
        return {i: (rc, w) for i, rc, w in EXIT_RE.findall(fh.read())}


def read_out(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8", "replace")
    if "PROGRAM ENDED AT" in text:
        status = "ended"
    elif "ABORT" in text:
        status = "abort"
    else:
        status = "incomplete"
    if "NOT converged" in text or "FAILED to converge" in text:
        scf = "not_converged"
    elif "outer SCF loop converged" in text or "SCF run converged" in text:
        scf = "converged"
    else:
        scf = "unknown"
    energy = ENERGY_RE.findall(text)
    mem = [int(x) for x in MEM_RE.findall(text)]
    grid = GRID_RE.findall(text)
    ranks = RANKS_RE.findall(text)
    return {"status": status, "scf": scf, "energy_Ha": energy[-1] if energy else "",
            "peak_mem_MiB": str(max(mem)) if mem else "", "grid_points": grid[0] if grid else "",
            "ranks": ranks[0] if ranks else "", "out_bytes": str(len(raw)),
            "out_sha256": hashlib.sha256(raw).hexdigest()}


def summarise(job_dir):
    exits = exits_of(job_dir)
    rows = []
    for inp in inputs_of(job_dir):
        row = dict.fromkeys(COLUMNS, "")
        row["input"] = inp
        row["exit"], row["wall_s"] = exits.get(inp, ("", ""))
        out = os.path.join(job_dir, inp[:-len(".inp")] + ".out")
        if os.path.exists(out):
            row.update(read_out(out))
        else:
            row["status"] = "not_run"
        rows.append(row)
    return rows


def write(job_dir, rows, force=False):
    path = os.path.join(job_dir, "summary.tsv")
    if os.path.exists(path) and not force:
        raise FileExistsError("%s exists (use --force)" % path)
    with open(path, "w") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            fh.write("\t".join(r[c] for c in COLUMNS) + "\n")
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dirs", nargs="+", help="job dirs with submit.sh")
    ap.add_argument("--force", action="store_true", help="overwrite summary.tsv")
    a = ap.parse_args(argv)
    for d in a.dirs:
        try:
            rows = summarise(d)
            path = write(d, rows, a.force)
        except (OSError, ValueError) as e:
            print("FAIL %s: %s" % (d, e), file=sys.stderr)
            return 1
        count = {}
        for r in rows:
            count[r["status"]] = count.get(r["status"], 0) + 1
        print("%s: %d inputs (%s)" % (path, len(rows), ", ".join(
            "%s %d" % kv for kv in sorted(count.items()))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
