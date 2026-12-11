#!/usr/bin/env python3
"""Frame -> label job map of one label set, for the extxyz export
(docs/dataset-umbrella-labels.md, Jobs and Output).

After a rerun a frame can lie in the range of more than one job dir; its labels come from
the job that converged it (doc: "Ranges overlap after a rerun"). CP2K aborts at the first
frame whose SCF does not converge, so a job labels a prefix of its range. For each job dir
SETDIR/jobs/*/ (job.json from make_label_jobs.py):
  - frames labelled n = data rows of REFTRAJ-1.ener = force blocks of REFTRAJ-frc-1.xyz =
    frames of REFTRAJ-pos-1.xyz = QS energies in REFTRAJ.out (else an error);
  - n < nframes only with "SCF run NOT converged" in REFTRAJ.out; n = nframes only with
    "PROGRAM ENDED" and no "SCF run NOT converged";
  - the n frames are the first n of first..last (stride); on them, as in check_labels.py:
    .ener step labels, positions = input frames (max |dx| <= 1e-6 A), elements of the
    positions and force blocks;
  - job ID from commit_at_start.txt.
Every job must use the same source trajectory, unchanged (sha256 = job.json), and every
frame 1..traj_frames must be labelled by exactly one job.

Output with --out (a new file; clean tree; commit recorded): TSV, '#' header lines, then
  frame  job_dir  job_id  row  step
row = 1-based position of the frame in the job's outputs (.ener row, force block, position
frame); step = its .ener step label. Without --out: the report only.
Standard library only (Python >= 3.6). Exit 0 if the map is complete, 1 otherwise:
  python3 -I src/dataset/label_map.py runs/labels/umbrella-v1 \
      --out runs/labels/umbrella-v1/label_map.tsv
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_labels import DX_MAX, HOST, INDEX, QS, read_ener, read_forces, read_xyz  # noqa: E402
from select_frames import sha256  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COLUMNS = ("frame", "job_dir", "job_id", "row", "step")
ERRORS = (OSError, ValueError, KeyError, IndexError, AttributeError)


def ranges(nums):
    """[1, 2, 3, 5] -> '1-3, 5'."""
    spans = []
    for k in sorted(nums):
        if spans and k == spans[-1][1] + 1:
            spans[-1][1] = k
        else:
            spans.append([k, k])
    return ", ".join("%d" % a if a == b else "%d-%d" % (a, b) for a, b in spans) or "none"


def job_frames(d, src):
    """One job dir -> dict(job, job_id, frames, steps, stop, dx); ValueError if inconsistent.

    src: {frame: (comment, atoms)} of the whole source trajectory.
    """
    with open(os.path.join(d, "job.json")) as fh:
        job = json.load(fh)
    want = list(range(job["first"], job["last"] + 1, job["stride"]))
    if len(want) != job["nframes"]:
        raise ValueError("job.json: %d frames in range, nframes %d" % (len(want), job["nframes"]))
    ener = read_ener(os.path.join(d, "REFTRAJ-1.ener"))
    frc = read_forces(os.path.join(d, "REFTRAJ-frc-1.xyz"))
    pos = read_xyz(os.path.join(d, "REFTRAJ-pos-1.xyz"))
    with open(os.path.join(d, "REFTRAJ.out")) as fh:
        out = fh.read()
    counts = (len(ener), len(frc), len(pos), len(QS.findall(out)))
    if len(set(counts)) != 1:
        raise ValueError(".ener %d, forces %d, positions %d, .out energies %d differ" % counts)
    n = counts[0]
    scf = "SCF run NOT converged" in out
    if n > len(want):
        raise ValueError("%d frames labelled, %d asked" % (n, len(want)))
    if n < len(want) and not scf:
        raise ValueError("%d of %d frames and no 'SCF run NOT converged'" % (n, len(want)))
    if n == len(want) and (scf or "PROGRAM ENDED" not in out):
        raise ValueError("all %d frames labelled, but an SCF failure or no PROGRAM ENDED" % n)
    done = want[:n]

    steps = [r[0] for r in ener]
    expected = ([job["first"]] + [int(INDEX.search(src[p][0]).group(1)) for p in done[1:]])[:n]
    if steps != expected:
        k = next(i for i in range(n) if steps[i] != expected[i])
        raise ValueError(".ener row %d: step %d, expected %d" % (k + 1, steps[k], expected[k]))

    dx = 0.0
    for k, p in enumerate(done):
        ref = src[p][1]
        els = [x[0] for x in ref]
        if [x[0] for x in pos[k + 1][1]] != els:
            raise ValueError("positions frame %d: elements differ from source frame %d" % (k + 1, p))
        if [x[0] for x in frc[k]] != els:
            raise ValueError("force block %d: elements differ from source frame %d" % (k + 1, p))
        dx = max([dx] + [abs(x[i] - y[i]) for x, y in zip(pos[k + 1][1], ref) for i in (1, 2, 3)])
    if dx > DX_MAX:
        raise ValueError("positions differ from the input frames: max |dx| = %.2e A" % dx)

    with open(os.path.join(d, "commit_at_start.txt")) as fh:
        hits = HOST.findall(fh.read())
    if not hits:
        raise ValueError("no job ID in commit_at_start.txt")
    return {"job": job, "job_id": hits[-1][0], "frames": done, "steps": steps,
            "stop": want[n] if n < len(want) else None, "dx": dx}


def build_map(setdir):
    """-> (rows, report lines, errors, (traj, sha256, traj_frames)).

    rows: (frame, job_dir, job_id, row, step) for each frame labelled by exactly one job.
    """
    jobs_dir = os.path.join(setdir, "jobs")
    names = sorted(x for x in os.listdir(jobs_dir)
                   if os.path.isfile(os.path.join(jobs_dir, x, "job.json")))
    if not names:
        raise ValueError("no job dirs with job.json in %s" % jobs_dir)
    metas = []
    for x in names:
        with open(os.path.join(jobs_dir, x, "job.json")) as fh:
            metas.append(json.load(fh))
    trajs = {(m["traj"], m["traj_sha256"], m["traj_frames"]) for m in metas}
    if len(trajs) != 1:
        raise ValueError("the jobs use %d different source trajectories" % len(trajs))
    traj, tsha, ntraj = trajs.pop()
    if sha256(traj) != tsha:
        raise ValueError("source trajectory changed: sha256 != job.json")
    src = read_xyz(traj)
    if len(src) != ntraj:
        raise ValueError("source has %d frames, job.json says %d" % (len(src), ntraj))

    owner, report, errors = {}, [], []
    for x in names:
        try:
            j = job_frames(os.path.join(jobs_dir, x), src)
        except ERRORS as e:
            errors.append("jobs/%s: %s: %s" % (x, type(e).__name__, e))
            continue
        for k, (p, s) in enumerate(zip(j["frames"], j["steps"])):
            owner.setdefault(p, []).append(("jobs/" + x, j["job_id"], k + 1, s))
        report.append("  jobs/%s  job %s: %d of %d frames (%s)%s"
                      % (x, j["job_id"], len(j["frames"]), j["job"]["nframes"],
                         ranges(j["frames"]),
                         "; SCF stop at frame %d" % j["stop"] if j["stop"] else ""))
    missing = [f for f in range(1, ntraj + 1) if f not in owner]
    dup = [f for f in sorted(owner) if len(owner[f]) > 1]
    if missing:
        errors.append("frames not labelled: %s" % ranges(missing))
    if dup:
        errors.append("frames labelled by more than one job: %s" % ranges(dup))
    rows = [(f,) + owner[f][0] for f in sorted(owner) if len(owner[f]) == 1]
    return rows, report, errors, (traj, tsha, ntraj)


def write_tsv(path, rows, header):
    with open(path, "w") as fh:
        fh.writelines("# %s\n" % h for h in header)
        fh.write("\t".join(COLUMNS) + "\n")
        fh.writelines("\t".join(str(v) for v in r) + "\n" for r in rows)


def git_state():
    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"],
                                   universal_newlines=True).strip()
    dirty = subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"],
                                    universal_newlines=True).strip()
    return head, bool(dirty)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("setdir", help="label set dir, e.g. runs/labels/umbrella-v1")
    ap.add_argument("--out", help="write the map here (a new file; needs a clean tree)")
    a = ap.parse_args(argv)
    commit = None
    if a.out:
        commit, dirty = git_state()
        if dirty:
            print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
            return 1
        if os.path.exists(a.out):
            print("refusing: %s exists" % a.out, file=sys.stderr)
            return 1
    try:
        rows, report, errors, (traj, tsha, ntraj) = build_map(a.setdir)
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    print("== %s" % a.setdir)
    print("\n".join(report))
    print("source %s sha256 %s, %d frames" % (traj, tsha[:12], ntraj))
    print("frames with labels from exactly one job: %d of %d" % (len(rows), ntraj))
    for e in errors:
        print("FAIL " + e)
    if errors:
        return 1
    if a.out:
        write_tsv(a.out, rows, [
            "label_map.py %s" % a.setdir,
            "commit %s" % commit,
            "date %s" % datetime.datetime.now().isoformat(timespec="seconds"),
            "source %s sha256 %s frames %d" % (traj, tsha, ntraj)])
        print("wrote %s: %d rows" % (a.out, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
