"""Unit tests for partb_frames.py on synthetic windows (docs/phase0-event-audit.md, Part B).

Run with the `analysis` env:  python -I -m unittest discover -s analysis/phase0/tests -v
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import partb_frames as pb  # noqa: E402
import umbrella_check as uc  # noqa: E402

L = 10.0
D_X, A_X = 9.0, 1.5          # D-A 2.5 Å through the boundary; δ = 2 d(D-H) - 2.5
STEPS = 100
INP = """      STEPS %d
      TIMESTEP 0.5
      TEMPERATURE 300.0
      ATOMS 1 2 3 2
      TARGET [angstrom] %.2f
      K [kcalmol*angstrom^-2] 60.0
      ABC 10.0 10.0 10.0
"""
SYM = ("O", "H", "O", "Zn")


def frame(d):
    """Positions with δ = d; atom 4 is a spectator that moves with d."""
    s = (d + 2.5) / 2.0
    return np.array([[D_X, 5.0, 5.0], [(D_X + s) % L, 5.0, 5.0], [A_X, 5.0, 5.0],
                     [5.0, 5.0 + d, 5.0]])


def write_part(d, steps, dfun):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "UMB-1.ener"), "w") as fh:
        fh.write("#  Step  Time  Kin  Temp  Pot  Cons  Used\n")
        for st in steps:
            fh.write("%d %.6f 0.1 300.0 -1.0 -1.0 1.0\n" % (st, 0.5 * st))
    with open(os.path.join(d, "UMB-pos-1.xyz"), "w") as fh:
        for st in steps:
            fh.write("%8d\n i = %8d, time = %12.3f, E = %20.10f\n" % (4, st, 0.5 * st, -1.0))
            for el, x in zip(SYM, frame(dfun(st))):
                fh.write("  %s %20.10f %20.10f %20.10f\n" % ((el,) + tuple(x)))


def make_window(cdir, d0, dfun, part1=None):
    """Window w<d0>; part1 = (last step, δ function) writes part1/ 0..last first."""
    w = os.path.join(cdir, pb.wname(d0))
    first = 0
    if part1:
        write_part(os.path.join(w, "part1"), range(0, part1[0] + 1), part1[1])
        first = part1[0] - 10            # steps first..part1 last written twice
    write_part(w, range(first, STEPS + 1), dfun)
    with open(os.path.join(w, "UMB.inp"), "w") as fh:
        fh.write(INP % (STEPS, d0))
    with open(os.path.join(w, "window.json"), "w") as fh:
        json.dump({"channel": "E9", "delta0": d0, "donor": 0, "H": 1, "acceptor": 2}, fh)
    return w


def write_series(cdir, delta_dir):
    """delta/<channel>_<window>.tsv as umbrella_check.py writes them."""
    for w in sorted(os.listdir(cdir)):
        wd = os.path.join(cdir, w)
        m = uc.merge(uc.sources(wd))
        dlt = uc.delta(m["pos"], 0, 1, 2, L)
        uc.write_delta(os.path.join(delta_dir, "E9_%s.tsv" % w),
                       (m["pos_steps"], m["pos_steps"] * 0.5, dlt))


def osc(c, a):
    return lambda st: c + a * np.sin(0.37 * st)


def make_channel(root):
    """Grid windows except w+0.70. Designed picks:
    -0.70: only the later copy of steps 50-60 (window dir) is within 0.05 -> step 60;
    -0.15: w-0.10 reaches -0.15 (δ in -0.16..-0.04); +0.15: w+0.10 never does (δ within
    ±0.04 of 0), so w+0.20 (δ 0.17..0.23); +0.70: no window -> missing."""
    cdir = os.path.join(root, "E9")
    make_window(cdir, -0.7, lambda st: -0.70 if 50 <= st <= 60 else -0.50,
                part1=(60, lambda st: -0.50))
    for c in (-0.5, -0.3, 0.0, 0.3, 0.5):
        make_window(cdir, c, osc(c, 0.08))
    make_window(cdir, -0.2, osc(-0.2, 0.08))
    make_window(cdir, -0.1, osc(-0.1, 0.06))
    make_window(cdir, 0.1, osc(0.0, 0.04))
    make_window(cdir, 0.2, osc(0.2, 0.03))
    delta_dir = os.path.join(root, "delta")
    write_series(cdir, delta_dir)
    return cdir, delta_dir


def expected(dfun, g):
    """Brute force: the last step whose δ (from the formula) is within 0.05 of g."""
    ok = [st for st in range(STEPS + 1) if abs(dfun(st) - g) <= 0.05 + 1e-12]
    return ok[-1] if ok else None


class TestPartBFrames(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cdir, self.ddir = make_channel(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_names_and_candidates(self):
        self.assertEqual(pb.wname(0.0), "w+0.00")
        self.assertEqual(pb.wname(-0.0), "w+0.00")
        self.assertEqual(pb.wname(-0.7), "w-0.70")
        self.assertEqual([pb.wname(c) for c in pb.candidates(-0.15)], ["w-0.10", "w-0.20"])
        self.assertEqual([pb.wname(c) for c in pb.candidates(0.15)], ["w+0.10", "w+0.20"])

    def test_rule(self):
        recs, missing, notes = pb.select([self.cdir], self.ddir)
        got = {r["grid_A"]: (r["window"], r["step"]) for r in recs}
        self.assertEqual(got[-0.7], ("w-0.70", 60))           # later copy of the step kept
        self.assertTrue(recs[0]["source"].endswith("w-0.70"))  # not part1/
        self.assertEqual(got[-0.15], ("w-0.10", expected(osc(-0.1, 0.06), -0.15)))
        self.assertEqual(got[0.15], ("w+0.20", expected(osc(0.2, 0.03), 0.15)))
        for g in (-0.5, -0.3, 0.0, 0.3, 0.5):
            self.assertEqual(got[g], (pb.wname(g), expected(osc(g, 0.08), g)))
        self.assertEqual([g for _, g in missing], [0.7])
        self.assertIn("no window w+0.70", notes[-1])
        for r in recs:
            self.assertLessEqual(abs(r["delta_A"] - r["grid_A"]), 0.05)
            self.assertEqual(r["symbols"], list(SYM))

    def test_outputs_read_back(self):
        recs, _, _ = pb.select([self.cdir], self.ddir)
        out = os.path.join(self.tmp.name, "out")
        files = pb.write_outputs(out, recs)
        self.assertEqual(sorted(os.path.basename(f) for f in files), ["E9.xyz", "manifest.tsv"])
        back = pb.read_frames(os.path.join(out, "E9.xyz"))
        self.assertEqual(len(back), 8)
        kv, sym, x = back[0]
        self.assertEqual((kv["grid"], kv["window"], kv["step"]), ("-0.70", "w-0.70", "60"))
        self.assertLess(float(np.abs(x - frame(-0.70)).max()), 1e-9)
        with open(os.path.join(out, "manifest.tsv")) as fh:
            rows = fh.read().splitlines()
        self.assertEqual(rows[0].split("\t"), list(pb.MANIFEST))
        self.assertEqual(rows[1].split("\t")[:4], ["E9", "-0.70", "w-0.70", "60"])

    def test_series_mismatch_fails(self):
        p = os.path.join(self.ddir, "E9_w-0.50.tsv")
        with open(p) as fh:
            lines = fh.readlines()
        lines[5] = lines[5].rsplit("\t", 1)[0] + "\t9.000000\n"
        with open(p, "w") as fh:
            fh.writelines(lines)
        with self.assertRaises(ValueError):
            pb.select([self.cdir], self.ddir)

    def test_incomplete_window_fails(self):
        w = os.path.join(self.cdir, "w-0.30")
        with open(os.path.join(w, "UMB.inp"), "w") as fh:
            fh.write(INP % (STEPS + 50, -0.3))
        with self.assertRaises(ValueError):
            pb.select([self.cdir], self.ddir)


if __name__ == "__main__":
    unittest.main()
