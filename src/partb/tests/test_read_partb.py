"""read_partb.py on synthetic job dirs (stdlib only).

Run: python3 -I -m unittest discover -s src/partb/tests
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import read_partb as rp  # noqa: E402

E0 = -300.0
EDGE = {"E1": "22.0", "E2": "24.5", "E3": "27.0"}
OUT_OK = """ GLOBAL| Total number of message passing processes                           %(ranks)d
 GLOBAL| Number of threads for this process                                   %(threads)d
%(warn)s  *** SCF run %(scf)s in    27 steps ***
 ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:             %(energy).12f
%(end)s"""
END = "  **** **** ******  **  PROGRAM ENDED AT                 2026-12-29 11:06:31.204\n"
WARN = " *** WARNING in hfx_energy_potential.F:587 :: The Kohn Sham matrix is not 100% ***\n"


def ref_kcal(d):
    """Synthetic reference profile: 5 kcal/mol per grid step."""
    return 5.0 * rp.GRID.index(d)


def name(ch, d, level, opts=()):
    cut, rel = rp.CUTOFFS.get(level, rp.DEFAULT_CUTOFFS)
    return "%s_d%s_%s_c%s-%s%s.inp" % (ch, d, level, cut, rel, "".join("_" + o for o in opts))


class JobDir(object):
    """A synthetic make_cluster_job.py dir: inputs, outputs, coords, commit_at_start.txt."""

    def __init__(self, root, sub, job="100", host="n12", ranks=112, threads=2):
        self.d = os.path.join(root, sub)
        os.makedirs(self.d)
        self.ranks, self.threads = ranks, threads
        self.log = ["2026-12-29 10:00:00 job %s on %s, generated at commit abc" % (job, host)]

    def add(self, ch, d, level, energy, opts=None, kind="ok", wall=3600, cut=None, abc=None,
            coord=None, pairlist=None, rc="0"):
        if opts is None:
            opts = ("pl",) if level in rp.HFX else ()
        inp = name(ch, d, level, opts)
        c, r = rp.CUTOFFS.get(level, rp.DEFAULT_CUTOFFS)
        if cut:
            c, r = cut
        pl = ("pl" in opts) if pairlist is None else pairlist
        cfile = "coord_%s_d%s.xyz" % (ch, d)
        with open(os.path.join(self.d, cfile), "w") as fh:
            fh.write(coord if coord is not None else "1\n%s %s\nH 0 0 0\n" % (ch, d))
        text = ("&GLOBAL\n  PROJECT %s\n&END\n    &MGRID\n      CUTOFF %s\n      REL_CUTOFF %s\n"
                "    &END\n%s      ABC %s\n      COORD_FILE_NAME %s\n" % (
                    inp[:-4], c, r, "      MIN_PAIR_LIST_RADIUS -1\n" if pl else "",
                    abc or " ".join([EDGE[ch]] * 3), cfile))
        with open(os.path.join(self.d, inp), "w") as fh:
            fh.write(text)
        if kind == "none":
            return inp
        out = OUT_OK % {"ranks": self.ranks, "threads": self.threads, "energy": energy,
                        "warn": WARN if kind == "warn" else "",
                        "scf": "NOT converged" if kind == "notconv" else "converged",
                        "end": "" if kind == "running" else END}
        if kind == "abort":
            out = out.replace(END, " [ABORT] SCF run NOT converged\n")
        with open(os.path.join(self.d, inp[:-4] + ".out"), "w") as fh:
            fh.write(out)
        if kind != "running":
            self.log.append("2026-12-29 11:00:00 %s exit %s wall %d s" % (inp, rc, wall))
        return inp

    def close(self):
        with open(os.path.join(self.d, "commit_at_start.txt"), "w") as fh:
            fh.write("\n".join(self.log) + "\n")
        return self.d


def full_set(root, offset=None, spread=None, skip=(), wall=None):
    """All 3 x 9 x 12 points in one dir. offset(ch, d, level) and spread(ch, d) in kcal/mol
    are added to the reference profile for the level and for RPA; skip: points left out."""
    j = JobDir(root, "all")
    for ch in rp.CHANNELS:
        for d in rp.GRID:
            for level in rp.ALL_LEVELS:
                if (ch, d, level) in skip:
                    continue
                kcal = ref_kcal(d)
                if level == rp.CROSS and spread:
                    kcal += spread(ch, d)
                elif level not in (rp.REF, rp.CROSS) and offset:
                    kcal += offset(ch, d, level)
                w = wall(level) if wall else 3600
                j.add(ch, d, level, E0 + kcal / rp.HA_KCAL, wall=w)
    return j.close()


def run(dirs):
    points, errors = rp.collect(dirs)
    return points, errors, rp.read(points) if not errors else None


def verdict(vrows, ch, level):
    return [r for r in vrows if r["channel"] == ch and r["level"] == level][0]


class Reading(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_adequate_labels_kept_cheapest(self):
        walls = {lv: 1000 + 100 * i for i, lv in enumerate(rp.ALL_LEVELS)}
        walls["blyp-d3_tzv2p"] = 500
        d = full_set(self.root, offset=lambda ch, dd, lv: 1.0 if dd != "-0.70" else 0.0,
                     wall=lambda lv: walls[lv])
        points, errors, (prows, vrows, summary) = run([d])
        self.assertEqual(errors, [])
        self.assertTrue(all(r["verdict"] == "adequate" for r in vrows))
        self.assertEqual(len(vrows), 3 * len(rp.LEVELS))
        self.assertEqual(summary["labels"], "kept")
        self.assertEqual(summary["cheapest"], {ch: "blyp-d3_tzv2p" for ch in rp.CHANNELS})
        v = verdict(vrows, "E2", rp.LABEL_LEVEL)
        self.assertEqual((v["n_frames"], v["max_abs_e_kcal"], v["n_uncertain"]), ("8", "1.0000", "0"))
        self.assertEqual(v["core_h_mean"], "%.4f" % (1000 * 112 * 2 / 3600.0))
        self.assertEqual(v["hosts"], "n12")
        p = [r for r in prows if (r["channel"], r["level"], r["delta"])
             == ("E3", "pbe0-d3_tzv2p", "+0.70")][0]
        self.assertEqual((p["dE_kcal"], p["dE_ref_kcal"], p["e_kcal"]), ("41.0000", "40.0000", "1.0000"))

    def test_threshold_and_not_adequate(self):
        def offset(ch, dd, lv):
            if dd != "+0.30":
                return 0.0
            return {rp.LABEL_LEVEL: 2.001 if ch == "E1" else 1.999,
                    "revpbe-d3_tzv2p": -2.5}.get(lv, 0.0)
        points, errors, (prows, vrows, summary) = run([full_set(self.root, offset=offset)])
        self.assertEqual(verdict(vrows, "E1", rp.LABEL_LEVEL)["verdict"], "not_adequate")
        self.assertEqual(verdict(vrows, "E2", rp.LABEL_LEVEL)["verdict"], "adequate")
        v = verdict(vrows, "E3", "revpbe-d3_tzv2p")
        self.assertEqual((v["verdict"], v["max_abs_e_kcal"], v["at_delta"]),
                         ("not_adequate", "2.5000", "+0.30"))
        self.assertEqual(summary["labels"], "ADR_with_owner")

    def test_uncertain_frames_left_out_then_inconclusive(self):
        bad3 = ("-0.50", "+0.15", "+0.50")
        off = lambda ch, dd, lv: 5.0 if (ch == "E2" and dd in bad3 and lv == "blyp-d3_tzv2p") else 0.0
        spread = lambda ch, dd: (1.5 if (ch == "E2" and dd in bad3)
                                 else 0.0 if dd == rp.ANCHOR else 0.9)
        points, errors, (prows, vrows, summary) = run([full_set(self.root, off, spread)])
        self.assertEqual(summary["channels"]["E2"], {"status": "ok", "uncertain": sorted(bad3)})
        v = verdict(vrows, "E2", "blyp-d3_tzv2p")
        self.assertEqual((v["verdict"], v["n_frames"], v["n_uncertain"]), ("adequate", "5", "3"))
        self.assertEqual(summary["labels"], "kept")
        bad4 = bad3 + ("+0.70",)
        spread4 = lambda ch, dd: 1.5 if (ch == "E2" and dd in bad4) else 0.0
        tmp2 = tempfile.TemporaryDirectory()
        self.addCleanup(tmp2.cleanup)
        points, errors, (prows, vrows, summary) = run([full_set(tmp2.name, spread=spread4)])
        self.assertEqual(summary["channels"]["E2"]["status"], "inconclusive")
        self.assertTrue(all(r["verdict"] == "inconclusive" for r in vrows if r["channel"] == "E2"))
        self.assertTrue(all(r["verdict"] == "adequate" for r in vrows if r["channel"] != "E2"))
        self.assertEqual(summary["labels"], "ADR_with_owner")

    def test_selection(self):
        skip = {("E1", "-0.15", rp.LABEL_LEVEL), ("E1", "+0.50", "pbe0-d3_tzv2p_admm"),
                ("E2", "-0.30", rp.CROSS), ("E3", "+0.00", "b3lyp-d3_tzv2p"),
                ("E3", "+0.15", "revpbe0-d3_tzv2p")}
        d1 = full_set(self.root, skip=skip)
        j = JobDir(self.root, "rerun", job="200", host="n10", ranks=64, threads=1)
        e = E0 + ref_kcal("-0.15") / rp.HA_KCAL
        j.add("E1", "-0.15", rp.LABEL_LEVEL, e - 1.0, opts=("s300",), kind="abort")
        j.add("E1", "-0.15", rp.LABEL_LEVEL, e, opts=())
        e = E0 + ref_kcal("+0.50") / rp.HA_KCAL
        j.add("E1", "+0.50", "pbe0-d3_tzv2p_admm", e - 1.0, opts=(), kind="warn")
        j.add("E1", "+0.50", "pbe0-d3_tzv2p_admm", e + 5e-7, opts=("pl",))
        j.add("E1", "+0.50", "pbe-d3_tzv2p", e + 2e-7, opts=(), kind="warn")
        j.add("E3", "+0.00", "b3lyp-d3_tzv2p", E0 + ref_kcal("+0.00") / rp.HA_KCAL + 1e-5)
        j.add("E3", "+0.15", "revpbe0-d3_tzv2p", E0 + ref_kcal("+0.15") / rp.HA_KCAL,
              kind="running")
        d2 = j.close()
        j3 = JobDir(self.root, "dup", job="300", host="n12")
        j3.add("E3", "+0.00", "b3lyp-d3_tzv2p", E0 + ref_kcal("+0.00") / rp.HA_KCAL)
        d3 = j3.close()
        points, errors, (prows, vrows, summary) = run([d1, d2, d3])
        self.assertEqual(errors, [])
        p = points[("E1", "-0.15", rp.LABEL_LEVEL)]
        self.assertEqual((p["status"], p["n_candidates"], p["n_valid"]), ("ok", 2, 1))
        self.assertEqual(p["use"]["host"], "n10")
        self.assertEqual(p["use"]["core_h"], "%.4f" % (3600 * 64 / 3600.0))
        self.assertEqual(points[("E1", "+0.50", "pbe0-d3_tzv2p_admm")]["n_valid"], 1)
        p = points[("E1", "+0.50", "pbe-d3_tzv2p")]           # warning counts only for HFX
        self.assertEqual((p["status"], p["n_valid"]), ("ok", 2))
        self.assertEqual(points[("E3", "+0.00", "b3lyp-d3_tzv2p")]["status"], "conflict")
        self.assertEqual(points[("E3", "+0.15", "revpbe0-d3_tzv2p")]["status"], "missing")
        self.assertEqual(verdict(vrows, "E1", rp.LABEL_LEVEL)["verdict"], "adequate")
        self.assertEqual(verdict(vrows, "E1", rp.LABEL_LEVEL)["hosts"], "n10,n12")
        self.assertEqual(verdict(vrows, "E1", "pbe0-d3_tzv2p_admm")["verdict"], "adequate")
        self.assertEqual(verdict(vrows, "E3", "b3lyp-d3_tzv2p")["verdict"],
                         "no_verdict_level_incomplete")
        self.assertEqual(verdict(vrows, "E3", "revpbe0-d3_tzv2p")["verdict"],
                         "no_verdict_level_incomplete")
        self.assertTrue(all(r["verdict"] == "no_verdict_reference_incomplete"
                            for r in vrows if r["channel"] == "E2"))
        self.assertEqual(summary["labels"], "pending")
        rows = rp.point_rows(points)
        r = [x for x in rows if (x["channel"], x["delta"], x["level"])
             == ("E1", "-0.15", rp.LABEL_LEVEL)][0]
        self.assertIn("abort", r["invalid"])
        self.assertIn("scf_not_converged", r["invalid"])

    def test_refusals(self):
        cases = {
            "cutoff": dict(cut=("700", "60")),
            "pairlist": dict(pairlist=False),
            "cell": dict(abc="30.0 30.0 30.0"),
            "coord": dict(coord="1\nother\nO 0 0 0\n"),
            "option": dict(opts=("pl", "m4")),
        }
        for why, kw in sorted(cases.items()):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            d1 = full_set(tmp.name)
            j = JobDir(tmp.name, "extra")
            j.add("E1", "+0.30", "pbe0-d3_tzv2p", E0, **kw)
            points, errors = rp.collect([d1, j.close()])
            self.assertEqual(len(errors), 1, (why, errors))

    def test_hfxmem_accepted(self):
        d1 = full_set(self.root)
        j = JobDir(self.root, "extra")
        j.add("E1", "+0.30", "pbe0-d3_tzv2p", E0, opts=("pl", "hm11500"))
        points, errors = rp.collect([d1, j.close()])
        self.assertEqual(errors, [])

    def test_main_inventory_and_out(self):
        d = full_set(self.root)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(rp.main(["--inventory", d]), 0)
        text = buf.getvalue()
        self.assertIn("ok 9 miss 0 confl 0 dup 0", text)
        self.assertNotIn("-300", text)
        self.assertNotIn("kcal", text)
        out = os.path.join(self.root, "read")
        saved = rp.git_state
        rp.git_state = lambda: ("c0ffee", False)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(rp.main(["--out", out, d]), 0)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(rp.main(["--out", out, d]), 1)    # exists
            rp.git_state = lambda: ("c0ffee", True)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(rp.main(["--out", out + "2", d]), 1)  # dirty tree
        finally:
            rp.git_state = saved
        self.assertEqual(sorted(os.listdir(out)),
                         ["points.tsv", "profiles.tsv", "read.json", "verdicts.tsv"])
        with open(os.path.join(out, "points.tsv")) as fh:
            self.assertEqual(len(fh.read().splitlines()), 1 + 3 * 9 * 12)
        with open(os.path.join(out, "verdicts.tsv")) as fh:
            self.assertEqual(len(fh.read().splitlines()), 1 + 3 * 10)


if __name__ == "__main__":
    unittest.main()
