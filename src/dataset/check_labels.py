#!/usr/bin/env python3
"""Per-job checks of the CP2K REFTRAJ label jobs (docs/dataset-umbrella-labels.md, Jobs).

For each job dir made by make_label_jobs.py (it reads job.json):
  - source trajectory unchanged: sha256 = job.json traj_sha256;
  - frames labelled = frames asked: data rows of REFTRAJ-1.ener, force blocks of
    REFTRAJ-frc-1.xyz, frames of REFTRAJ-pos-1.xyz and QS energies in REFTRAJ.out all equal
    job.json nframes; "PROGRAM ENDED" in REFTRAJ.out;
  - .ener step labels: row 1 = FIRST_SNAPSHOT, later rows = the "i =" of their source frame
    (REFTRAJ behaviour seen in the legacy run, journal 2026-12-09);
  - positions written by CP2K = input frames first..last (stride): elements equal and
    max |dx| <= 1e-6 A (the T0 limit); force blocks: one line per atom, same elements;
  - no "SCF run NOT converged" in REFTRAJ.out;
  - stress tensor printed: reported, not a failure (the legacy labels carry none).
Also prints the host (commit_at_start.txt) and the time per frame (.ener UsedTime): frame 1
and the median of the others.
Standard library only (Python >= 3.6). Exit 0 if every job passes, 1 otherwise:
  python3 -I src/dataset/check_labels.py runs/labels/umbrella-v1/jobs/f*
"""
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from select_frames import sha256  # noqa: E402

DX_MAX = 1e-6  # Angstrom, as in T0 (check_t0.py)
QS = re.compile(r"ENERGY\| Total FORCE_EVAL \( QS \) energy \[a\.u\.\]:\s+(\S+)")
HOST = re.compile(r"job (\d+) on (\S+?),")
INDEX = re.compile(r"i =\s*(\d+)")


def read_xyz(path, want=None):
    """Frames of an xyz file -> {1-based position: (comment, [(el, x, y, z)])}; all if want is None."""
    want = None if want is None else set(want)
    got, k = {}, 0
    with open(path) as fh:
        while want is None or len(got) < len(want):
            head = fh.readline()
            if not head.strip():
                break
            n = int(head)
            comment = fh.readline()
            k += 1
            atoms = []
            for _ in range(n):
                s = fh.readline().split()
                if len(s) < 4:
                    raise ValueError("%s: frame %d is truncated" % (path, k))
                atoms.append((s[0], float(s[1]), float(s[2]), float(s[3])))
            if want is None or k in want:
                got[k] = (comment.strip(), atoms)
    return got


def read_ener(path):
    """REFTRAJ-1.ener -> [(step label, potential energy, UsedTime)]."""
    with open(path) as fh:
        rows = [l.split() for l in fh if l.strip() and not l.lstrip().startswith("#")]
    return [(int(r[0]), float(r[4]), float(r[-1])) for r in rows]


def read_forces(path):
    """REFTRAJ-frc-1.xyz -> list of blocks, each [(el, fx, fy, fz)]; an unfinished block is dropped."""
    blocks, cur = [], None
    with open(path) as fh:
        for l in fh:
            if l.lstrip().startswith("# Atom"):
                cur = []
            elif cur is not None and l.lstrip().startswith("SUM OF ATOMIC FORCES"):
                blocks.append(cur)
                cur = None
            elif cur is not None and l.strip():
                s = l.split()
                cur.append((s[2], float(s[3]), float(s[4]), float(s[5])))
    return blocks


def check_job(d):
    """Return (passed, report lines) for one job dir."""
    lines = []
    state = {"ok": True}

    def rec(name, good, detail):
        state["ok"] = state["ok"] and good
        lines.append("  %-4s %s: %s" % ("ok" if good else "FAIL", name, detail))

    try:
        with open(os.path.join(d, "job.json")) as fh:
            job = json.load(fh)
        n = job["nframes"]
        want = list(range(job["first"], job["last"] + 1, job["stride"]))
        rec("job.json", len(want) == n, "frames %d-%d stride %d, %d frames"
            % (job["first"], job["last"], job["stride"], n))

        sha = sha256(job["traj"])
        rec("source trajectory sha256", sha == job["traj_sha256"], sha[:12])

        ener = read_ener(os.path.join(d, "REFTRAJ-1.ener"))
        frc = read_forces(os.path.join(d, "REFTRAJ-frc-1.xyz"))
        pos = read_xyz(os.path.join(d, "REFTRAJ-pos-1.xyz"))
        with open(os.path.join(d, "REFTRAJ.out")) as fh:
            out = fh.read()
        nqs = len(QS.findall(out))
        counts = (len(ener), len(frc), len(pos), nqs)
        rec("frames labelled", all(c == n for c in counts),
            ".ener %d, forces %d, positions %d, .out energies %d, of %d" % (counts + (n,)))
        rec("PROGRAM ENDED", "PROGRAM ENDED" in out, "in REFTRAJ.out" if "PROGRAM ENDED" in out
            else "not in REFTRAJ.out")

        src = read_xyz(job["traj"], want)
        if sorted(src) != want:
            raise ValueError("source has frames %s, wanted %s" % (sorted(src)[-1:], want[-1:]))
        expected = [job["first"]] + [int(INDEX.search(src[p][0]).group(1)) for p in want[1:]]
        got = [r[0] for r in ener]
        bad = [k for k in range(max(len(got), len(expected)))
               if k >= len(got) or k >= len(expected) or got[k] != expected[k]]
        rec(".ener step labels", not bad, "%s..%s" % (got[:1], got[-1:]) if not bad else
            "row %d: %s, expected %s" % (bad[0] + 1, got[bad[0]:bad[0] + 1],
                                          expected[bad[0]:bad[0] + 1]))

        el_ok, dx = len(pos) == n, 0.0
        for k, p in enumerate(want):
            if k + 1 not in pos:
                break
            a, b = pos[k + 1][1], src[p][1]
            el_ok = el_ok and [x[0] for x in a] == [x[0] for x in b]
            dx = max([dx] + [abs(x[i] - y[i]) for x, y in zip(a, b) for i in (1, 2, 3)])
        rec("positions = input frames", el_ok and dx <= DX_MAX,
            "max |dx| = %.2e A, elements and frame count equal: %s" % (dx, el_ok))

        els = [x[0] for x in src[want[0]][1]]
        fbad = [k + 1 for k, b in enumerate(frc) if [x[0] for x in b] != els]
        rec("force blocks", not fbad and len(frc) == n,
            "%d atoms each, elements equal" % len(els) if not fbad else "bad blocks %s" % fbad[:5])

        nconv = out.count("SCF run NOT converged")
        rec("SCF", nconv == 0, "%d 'SCF run NOT converged'" % nconv)

        stress = "STRESS|" in out or "STRESS TENSOR" in out
        host = "unknown"
        cpath = os.path.join(d, "commit_at_start.txt")
        if os.path.exists(cpath):
            with open(cpath) as fh:
                hits = HOST.findall(fh.read())
            if hits:
                host = "%s (job %s)" % (hits[-1][1], hits[-1][0])
        times = [r[2] for r in ener]
        rest = ("median %.1f s (min %.1f, max %.1f) over frames 2-%d"
                % (statistics.median(times[1:]), min(times[1:]), max(times[1:]), len(times))
                if len(times) > 1 else "no later frames")
        lines.append("  info host %s; stress tensor printed: %s" % (host, "yes" if stress else "no"))
        lines.append("  info time per frame: frame 1 %.1f s; %s"
                     % (times[0], rest) if times else "  info time per frame: no frames")
    except (OSError, ValueError, KeyError, IndexError, AttributeError) as e:
        rec("read", False, "%s: %s" % (type(e).__name__, e))
    return state["ok"], lines


def main(argv=None):
    dirs = sys.argv[1:] if argv is None else argv
    if not dirs:
        print(__doc__)
        return 2
    npass = 0
    for d in dirs:
        ok, lines = check_job(d)
        npass += ok
        print("== %s: %s" % (d, "PASS" if ok else "FAIL"))
        print("\n".join(lines))
    print("%d job(s): %d pass, %d fail" % (len(dirs), npass, len(dirs) - npass))
    return 0 if npass == len(dirs) else 1


if __name__ == "__main__":
    sys.exit(main())
