#!/usr/bin/env python3
"""Read Part B by its reading rule (docs/phase0-event-audit.md, Part B; claim ID-6).

Inputs: the job dirs given on the command line (make_cluster_job.py dirs with submit.sh and
commit_at_start.txt). Every <CH>_d<GRID>_<LEVEL>_c<CUTOFF>-<REL_CUTOFF>[_pl][_s<n>][_hm<MiB>].inp in
them with an .out next to it is a candidate for the point (channel, δ, level).

A candidate is valid if its output ended (PROGRAM ENDED, no ABORT), its SCF converged, its
exit line in commit_at_start.txt is 0, its energy is a number, and, for a level with HFX
(hybrids, ADMM, MP2, RPA), the output has no hfx_energy_potential.F:587 warning. Checked
for every candidate, valid or not (refused otherwise): CUTOFF/REL_CUTOFF as Settings (650/65
for pbe-d3_dzvp, 800/60 for the rest) and as the name; MIN_PAIR_LIST_RADIUS -1 if and only
if the name has _pl; one cubic cell, the same for every input of a channel; for each
(channel, δ), the same coordinate file bytes in every input.

Selection: a point with no valid candidate is missing; with more than one, the valid ones
must agree within DUP_HA (else the point is a conflict) and the first by path is used.

Reading (the rule): ΔE_i = E_i - E(δ = -0.70) in kcal/mol per level and channel; reference
mp2_ccgrb-t; e_i = ΔE_i(level) - ΔE_i(reference); frame i (i != -0.70) is reference
uncertain if |ΔE_i(mp2_ccgrb-t) - ΔE_i(rpa_ccgrb-t)| > 1.0; more than 3 uncertain frames:
channel inconclusive; else a level is adequate if max |e_i| over the other frames <= 2.0.
No verdict where a point is missing or a conflict. Labels kept if pbe-d3_dzvp is adequate
in E1, E2 and E3. Cost per point: wall (commit_at_start.txt) x MPI ranks x threads, in
core-hours; per level and channel, the mean over its 9 points and the hosts they ran on.

  python3 -I src/partb/read_partb.py --inventory DIR...   validity and selection only;
                                                           no energy is printed
  python3 -I src/partb/read_partb.py --out OUT DIR...      the reading: OUT/points.tsv,
      profiles.tsv, verdicts.tsv, read.json (new dir; needs a clean tree)

Standard library only (Python >= 3.6).
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import read_tests  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CHANNELS = ("E1", "E2", "E3")
GRID = ("-0.70", "-0.50", "-0.30", "-0.15", "+0.00", "+0.15", "+0.30", "+0.50", "+0.70")
ANCHOR = "-0.70"
REF, CROSS = "mp2_ccgrb-t", "rpa_ccgrb-t"
LEVELS = ("pbe-d3_dzvp", "pbe-d3_tzv2p", "revpbe-d3_tzv2p", "blyp-d3_tzv2p",
          "pbe0-d3_tzv2p", "revpbe0-d3_tzv2p", "b3lyp-d3_tzv2p",
          "pbe0-d3_tzv2p_admm", "revpbe0-d3_tzv2p_admm", "b3lyp-d3_tzv2p_admm")
LABEL_LEVEL = "pbe-d3_dzvp"
ALL_LEVELS = LEVELS + (REF, CROSS)
HFX = frozenset(lv for lv in ALL_LEVELS if lv.split("-")[0] in ("pbe0", "revpbe0", "b3lyp")
                or lv in (REF, CROSS))
CUTOFFS = {LABEL_LEVEL: ("650", "65")}
DEFAULT_CUTOFFS = ("800", "60")
HA_KCAL = 627.5094740631      # kcal/mol per hartree, as the pB-T2 reading (journal 2026-12-13)
TOL_KCAL = 2.0                # adequate if max |e_i| <= this
UNCERTAIN_KCAL = 1.0          # reference uncertain if |ΔE(MP2) - ΔE(RPA)| > this
MAX_UNCERTAIN = 3             # more uncertain frames than this: channel inconclusive
DUP_HA = 1e-6                 # valid duplicates of one point must agree within this
HFX_WARN = "hfx_energy_potential.F:587"
NAME_RE = re.compile(r"^(E[123])_d([-+]\d\.\d\d)_(.+?)_c(\d+)-(\d+)((?:_[a-z0-9]+)*)\.inp$")
OPTION_RE = re.compile(r"^(pl|s\d+|hm\d+)$")
JOB_RE = re.compile(r"^\S+ \S+ job (\d+) on (\S+),")
EXIT_RE = re.compile(r"^\S+ \S+ (\S+\.inp) exit (\d+) wall (\d+) s$")
THREADS_RE = re.compile(r"GLOBAL\| Number of threads for this process\s+(\d+)")
POINT_COLS = ("channel", "delta", "level", "status", "n_candidates", "n_valid", "path",
              "out_sha256", "energy_Ha", "job", "host", "wall_s", "ranks", "threads",
              "core_h", "invalid")
PROFILE_COLS = ("channel", "level", "delta", "dE_kcal", "dE_ref_kcal", "e_kcal",
                "dE_cross_kcal", "ref_spread_kcal", "uncertain")
VERDICT_COLS = ("channel", "level", "verdict", "n_frames", "n_uncertain", "max_abs_e_kcal",
                "at_delta", "core_h_mean", "hosts")


def parse_name(name):
    """-> (channel, delta, level, cutoff, rel_cutoff, options) or None if not a Part B name."""
    m = NAME_RE.match(name)
    if not m:
        return None
    ch, d, level, cut, rel, opts = m.groups()
    return ch, d, level, cut, rel, tuple(o for o in opts.split("_") if o)


def read_input(path):
    with open(path) as fh:
        text = fh.read()
    def all_of(key):
        return re.findall(r"^\s*%s\s+(.+?)\s*$" % key, text, re.M)
    return {"cutoff": all_of("CUTOFF"), "rel_cutoff": all_of("REL_CUTOFF"),
            "pairlist": all_of("MIN_PAIR_LIST_RADIUS"), "abc": all_of("ABC"),
            "coord": all_of("COORD_FILE_NAME")}


def exits_of(job_dir):
    """-> {input: (exit, wall_s, job, host)}; the last exit line of an input wins."""
    path = os.path.join(job_dir, "commit_at_start.txt")
    out, job, host = {}, "", ""
    if not os.path.exists(path):
        return out
    with open(path) as fh:
        for line in fh:
            line = line.rstrip("\n")
            m = JOB_RE.match(line)
            if m:
                job, host = m.groups()
                continue
            m = EXIT_RE.match(line)
            if m:
                out[m.group(1)] = (m.group(2), m.group(3), job, host)
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def candidate(job_dir, inp, exits, errors):
    """One input with an .out: its checks, its validity and its numbers."""
    ch, d, level, cut, rel, opts = parse_name(inp)
    path = os.path.join(job_dir, inp)
    where = os.path.relpath(path, REPO) if path.startswith(REPO) else path
    bad = [o for o in opts if not OPTION_RE.match(o)]
    if bad:
        errors.append("%s: option %s not allowed (only _pl, _s<n>, _hm<MiB>)" % (where, "_".join(bad)))
    if level not in ALL_LEVELS:
        errors.append("%s: level %s not in the Part B list" % (where, level))
    want = CUTOFFS.get(level, DEFAULT_CUTOFFS)
    inp_v = read_input(path)
    if (cut, rel) != want or inp_v["cutoff"] != [cut] or inp_v["rel_cutoff"] != [rel]:
        errors.append("%s: CUTOFF/REL_CUTOFF %s/%s, name %s-%s, Settings %s/%s" % (
            where, inp_v["cutoff"], inp_v["rel_cutoff"], cut, rel, want[0], want[1]))
    pl_name = "pl" in opts
    if inp_v["pairlist"] != (["-1"] if pl_name else []):
        errors.append("%s: MIN_PAIR_LIST_RADIUS %s with%s _pl in the name" % (
            where, inp_v["pairlist"], "" if pl_name else "out"))
    abc = inp_v["abc"]
    if len(abc) != 1 or len(set(abc[0].split())) != 1 or len(abc[0].split()) != 3:
        errors.append("%s: cell %s is not one cubic ABC line" % (where, abc))
    coord_sha = ""
    if len(inp_v["coord"]) != 1:
        errors.append("%s: %d COORD_FILE_NAME lines" % (where, len(inp_v["coord"])))
    else:
        cpath = os.path.join(job_dir, inp_v["coord"][0])
        if os.path.exists(cpath):
            coord_sha = sha256(cpath)
        else:
            errors.append("%s: coordinate file %s missing" % (where, inp_v["coord"][0]))
    out = read_tests.read_out(path[:-len(".inp")] + ".out")
    with open(path[:-len(".inp")] + ".out", "rb") as fh:
        text = fh.read().decode("utf-8", "replace")
    threads = THREADS_RE.findall(text)
    rc, wall, job, host = exits.get(inp, ("", "", "", ""))
    invalid = []
    if out["status"] != "ended":
        invalid.append(out["status"])
    if out["scf"] != "converged":
        invalid.append("scf_" + out["scf"])
    if rc != "0":
        invalid.append("exit_" + (rc or "none"))
    if level in HFX and HFX_WARN in text:
        invalid.append("hfx_warning")
    try:
        energy = float(out["energy_Ha"])
    except ValueError:
        energy = None
        invalid.append("energy")
    core_h = ""
    if wall and out["ranks"] and threads:
        core_h = "%.4f" % (int(wall) * int(out["ranks"]) * int(threads[0]) / 3600.0)
    return {"channel": ch, "delta": d, "level": level, "path": where, "abc": abc[0] if abc else "",
            "coord_sha256": coord_sha, "out_sha256": out["out_sha256"], "energy": energy,
            "energy_Ha": out["energy_Ha"], "job": job, "host": host, "wall_s": wall,
            "ranks": out["ranks"], "threads": threads[0] if threads else "", "core_h": core_h,
            "invalid": invalid}


def collect(job_dirs):
    """-> (points {(ch, d, level): point}, errors)."""
    errors, cands = [], []
    for job_dir in job_dirs:
        if not os.path.isdir(job_dir):
            errors.append("%s: not a dir" % job_dir)
            continue
        exits = exits_of(job_dir)
        for inp_path in sorted(glob.glob(os.path.join(job_dir, "*.inp"))):
            inp = os.path.basename(inp_path)
            if parse_name(inp) is None:
                errors.append("%s: not a Part B input name" % inp_path)
                continue
            if os.path.exists(inp_path[:-len(".inp")] + ".out"):
                cands.append(candidate(job_dir, inp, exits, errors))
    cells, coords = {}, {}
    for c in cands:
        cells.setdefault(c["channel"], set()).add(c["abc"])
        coords.setdefault((c["channel"], c["delta"]), set()).add(c["coord_sha256"])
    for ch, s in sorted(cells.items()):
        if len(s) != 1:
            errors.append("%s: %d different cells %s" % (ch, len(s), sorted(s)))
    for (ch, d), s in sorted(coords.items()):
        if len(s) != 1:
            errors.append("%s δ %s: %d different coordinate files" % (ch, d, len(s)))
    points = {}
    for ch in CHANNELS:
        for d in GRID:
            for level in ALL_LEVELS:
                mine = sorted((c for c in cands if (c["channel"], c["delta"], c["level"])
                               == (ch, d, level)), key=lambda c: c["path"])
                valid = [c for c in mine if not c["invalid"]]
                p = {"channel": ch, "delta": d, "level": level, "n_candidates": len(mine),
                     "n_valid": len(valid), "candidates": mine, "use": None}
                if not valid:
                    p["status"] = "missing"
                elif max(c["energy"] for c in valid) - min(c["energy"] for c in valid) > DUP_HA:
                    p["status"] = "conflict"
                else:
                    p["status"], p["use"] = "ok", valid[0]
                points[(ch, d, level)] = p
    for c in cands:
        if c["delta"] not in GRID:
            errors.append("%s: δ %s not on the grid" % (c["path"], c["delta"]))
    return points, errors


def profile(points, ch, level):
    """-> {delta: ΔE kcal/mol} if every point of (ch, level) is ok, else None."""
    ps = [points[(ch, d, level)] for d in GRID]
    if any(p["status"] != "ok" for p in ps):
        return None
    e0 = points[(ch, ANCHOR, level)]["use"]["energy"]
    return {p["delta"]: (p["use"]["energy"] - e0) * HA_KCAL for p in ps}


def cost(points, ch, level):
    used = [points[(ch, d, level)]["use"] for d in GRID]
    used = [u for u in used if u is not None]
    vals = [float(u["core_h"]) for u in used if u["core_h"]]
    mean = "%.4f" % (sum(vals) / len(vals)) if vals and len(vals) == len(used) else ""
    return mean, ",".join(sorted(set(u["host"] for u in used if u["host"])))


def read(points):
    """-> (profile rows, verdict rows, summary) by the reading rule."""
    prows, vrows, summary = [], [], {"channels": {}, "cheapest": {}, "labels": ""}
    for ch in CHANNELS:
        ref, cross = profile(points, ch, REF), profile(points, ch, CROSS)
        others = [d for d in GRID if d != ANCHOR]
        if ref is None or cross is None:
            ch_status, uncertain = "reference_incomplete", set()
        else:
            uncertain = set(d for d in others if abs(ref[d] - cross[d]) > UNCERTAIN_KCAL)
            ch_status = "inconclusive" if len(uncertain) > MAX_UNCERTAIN else "ok"
        summary["channels"][ch] = {"status": ch_status, "uncertain": sorted(uncertain)}
        adequate = []
        for level in ALL_LEVELS:
            prof = profile(points, ch, level)
            mean, hosts = cost(points, ch, level)
            if level in (REF, CROSS):
                if prof is not None:
                    for d in GRID:
                        prows.append(row_profile(ch, level, d, prof, ref, cross, uncertain))
                continue
            v = {"channel": ch, "level": level, "n_frames": "", "n_uncertain": str(len(uncertain)),
                 "max_abs_e_kcal": "", "at_delta": "", "core_h_mean": mean, "hosts": hosts}
            if ref is None or cross is None:
                v["verdict"] = "no_verdict_reference_incomplete"
            elif prof is None:
                v["verdict"] = "no_verdict_level_incomplete"
            else:
                for d in GRID:
                    prows.append(row_profile(ch, level, d, prof, ref, cross, uncertain))
                kept = [d for d in others if d not in uncertain]
                errs = [(abs(prof[d] - ref[d]), d) for d in kept]
                v["n_frames"] = str(len(kept))
                if errs:
                    worst = max(errs)
                    v["max_abs_e_kcal"], v["at_delta"] = "%.4f" % worst[0], worst[1]
                if ch_status == "inconclusive":
                    v["verdict"] = "inconclusive"
                elif errs and worst[0] <= TOL_KCAL:
                    v["verdict"] = "adequate"
                    adequate.append(level)
                else:
                    v["verdict"] = "not_adequate"
            vrows.append(v)
        priced = [(float(r["core_h_mean"]), r["level"]) for r in vrows
                  if r["channel"] == ch and r["level"] in adequate and r["core_h_mean"]]
        summary["cheapest"][ch] = min(priced)[1] if priced else ""
    label = [r["verdict"] for r in vrows if r["level"] == LABEL_LEVEL]
    if all(v == "adequate" for v in label):
        summary["labels"] = "kept"
    elif any(v in ("not_adequate", "inconclusive") for v in label):
        summary["labels"] = "ADR_with_owner"
    else:
        summary["labels"] = "pending"
    return prows, vrows, summary


def row_profile(ch, level, d, prof, ref, cross, uncertain):
    r = {"channel": ch, "level": level, "delta": d, "dE_kcal": "%.4f" % prof[d],
         "dE_ref_kcal": "", "e_kcal": "", "dE_cross_kcal": "", "ref_spread_kcal": "",
         "uncertain": ""}
    if ref is not None and cross is not None:
        r.update({"dE_ref_kcal": "%.4f" % ref[d], "e_kcal": "%.4f" % (prof[d] - ref[d]),
                  "dE_cross_kcal": "%.4f" % cross[d],
                  "ref_spread_kcal": "%.4f" % abs(ref[d] - cross[d]),
                  "uncertain": "yes" if d in uncertain else "no"})
    return r


def point_rows(points):
    rows = []
    for key in sorted(points, key=lambda k: (k[0], GRID.index(k[1]), ALL_LEVELS.index(k[2]))):
        p = points[key]
        r = dict.fromkeys(POINT_COLS, "")
        r.update({k: str(p[k]) for k in ("channel", "delta", "level", "status", "n_candidates",
                                         "n_valid")})
        u = p["use"]
        if u is not None:
            r.update({k: u[k] for k in ("path", "out_sha256", "energy_Ha", "job", "host",
                                        "wall_s", "ranks", "threads", "core_h")})
        r["invalid"] = ";".join("%s:%s" % (c["path"], ",".join(c["invalid"]))
                                for c in p["candidates"] if c["invalid"])
        rows.append(r)
    return rows


def write_tsv(path, cols, rows):
    with open(path, "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(r[c] for c in cols) + "\n")


def inventory(points):
    """Counts per (level, channel), no energies."""
    lines = ["%-24s %s" % ("level", "  ".join("%-22s" % ch for ch in CHANNELS))]
    for level in ALL_LEVELS:
        cells = []
        for ch in CHANNELS:
            st = [points[(ch, d, level)]["status"] for d in GRID]
            dup = sum(points[(ch, d, level)]["n_valid"] > 1 for d in GRID)
            cells.append("%-22s" % ("ok %d miss %d confl %d dup %d" % (
                st.count("ok"), st.count("missing"), st.count("conflict"), dup)))
        lines.append("%-24s %s" % (level, "  ".join(cells)))
    reasons = {}
    for p in points.values():
        for c in p["candidates"]:
            for why in c["invalid"]:
                reasons[why] = reasons.get(why, 0) + 1
    lines.append("invalid candidates: " + (", ".join(
        "%s %d" % kv for kv in sorted(reasons.items())) or "none"))
    return "\n".join(lines)


def git_state():
    head = subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"],
                                   universal_newlines=True).strip()
    dirty = subprocess.check_output(["git", "-C", REPO, "status", "--porcelain"],
                                    universal_newlines=True).strip()
    return head, bool(dirty)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dirs", nargs="+", help="Part B job dirs")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--inventory", action="store_true", help="validity and selection only")
    g.add_argument("--out", help="write the reading here (a new dir; needs a clean tree)")
    a = ap.parse_args(argv)
    commit = None
    if a.out:
        if os.path.exists(a.out):
            print("refusing: %s exists" % a.out, file=sys.stderr)
            return 1
        commit, dirty = git_state()
        if dirty:
            print("refusing: the repo tree is dirty (commit first)", file=sys.stderr)
            return 1
    points, errors = collect(a.dirs)
    if errors:
        for e in errors:
            print("FAIL " + e, file=sys.stderr)
        return 1
    if a.inventory:
        print(inventory(points))
        return 0
    prows, vrows, summary = read(points)
    os.makedirs(a.out)
    write_tsv(os.path.join(a.out, "points.tsv"), POINT_COLS, point_rows(points))
    write_tsv(os.path.join(a.out, "profiles.tsv"), PROFILE_COLS, prows)
    write_tsv(os.path.join(a.out, "verdicts.tsv"), VERDICT_COLS, vrows)
    meta = {"argv": sys.argv if argv is None else ["read_partb.py"] + list(argv),
            "commit": commit, "dirs": a.dirs, "reference": REF, "cross_check": CROSS,
            "anchor": ANCHOR, "grid": GRID, "ha_kcal": HA_KCAL, "tol_kcal": TOL_KCAL,
            "uncertain_kcal": UNCERTAIN_KCAL, "max_uncertain": MAX_UNCERTAIN,
            "dup_ha": DUP_HA, "summary": summary}
    with open(os.path.join(a.out, "read.json"), "w") as fh:
        json.dump(meta, fh, indent=1, sort_keys=True)
        fh.write("\n")
    for ch in CHANNELS:
        s = summary["channels"][ch]
        print("%s: %s, uncertain %s; cheapest adequate: %s" % (
            ch, s["status"], ",".join(s["uncertain"]) or "none",
            summary["cheapest"][ch] or "none"))
    for r in vrows:
        print("%s %-24s %-32s max|e| %s at %s" % (r["channel"], r["level"], r["verdict"],
                                                  r["max_abs_e_kcal"] or "-",
                                                  r["at_delta"] or "-"))
    print("labels: %s" % summary["labels"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
