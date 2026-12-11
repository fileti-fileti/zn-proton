"""Unit tests for the δ(t) part of umbrella_check.py on a synthetic window
(docs/phase0-event-audit.md, Parts B-D).

Run with the `analysis` env:  python -I -m unittest discover -s analysis/phase0/tests -v
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import umbrella_check as uc  # noqa: E402

L = 10.0
D_X, A_X = 9.0, 1.5          # D-A distance 2.5 Å through the boundary
INP = """ &MOTION
   &MD
      STEPS 1500
      TIMESTEP 0.5
      TEMPERATURE 300.0
   &END MD
 &END MOTION
      ATOMS 1 2 3 2
      TARGET [angstrom] -0.7
      K [kcalmol*angstrom^-2] 60.0
      ABC 10.0 10.0 10.0
"""


def s_of(step):
    """d(D-H) at a step: 0.9 -> 1.6 Å over 1500 steps, so δ = 2s - 2.5 goes -0.7 -> +0.7."""
    return 0.9 + 0.7 * step / 1500.0


def frame(step):
    xh = (D_X + s_of(step)) % L    # H written wrapped: it crosses x = L near step 214
    return np.array([[D_X, 5.0, 5.0], [xh, 5.0, 5.0], [A_X, 5.0, 5.0]])


def write_part(d, steps):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "UMB-1.ener"), "w") as fh:
        fh.write("#     Step Nr.  Time[fs]  Kin.[a.u.]  Temp[K]  Pot.[a.u.]  Cons Qty[a.u.]"
                 "  UsedTime[s]\n")
        for st in steps:
            fh.write("%10d %19.6f %19.9f %19.9f %19.9f %19.9f %19.9f\n"
                     % (st, 0.5 * st, 0.1, 300.0, -1.0, -1.0 + 1e-9 * st, 1.0))
    with open(os.path.join(d, "UMB-pos-1.xyz"), "w") as fh:
        for st in steps:
            fh.write("%8d\n i = %8d, time = %12.3f, E = %20.10f\n" % (3, st, 0.5 * st, -1.0))
            for el, x in zip(("O", "H", "O"), frame(st)):
                fh.write("  %s %20.10f %20.10f %20.10f\n" % ((el,) + tuple(x)))


def make_window(root, start_delta):
    """E1 w-0.70: part1/ steps 0-600, window dir 590-1500 (590-600 written twice)."""
    w = os.path.join(root, "E1", "w-0.70")
    write_part(os.path.join(w, "part1"), range(0, 601))
    write_part(w, range(590, 1501))
    for name in ("UMB.inp", "UMB-part.inp"):
        with open(os.path.join(w, name), "w") as fh:
            fh.write(INP)
    with open(os.path.join(w, "COORD.xyz"), "w") as fh:
        for el, x in zip(("O", "H", "O"), frame(0)):
            fh.write("  %s %20.10f %20.10f %20.10f\n" % ((el,) + tuple(x)))
    meta = {"channel": "E1", "delta0": -0.7, "donor": 0, "H": 1, "acceptor": 2,
            "start_delta": start_delta}
    with open(os.path.join(w, "window.json"), "w") as fh:
        json.dump(meta, fh)
    return w, meta


class TestDelta(unittest.TestCase):
    def test_minimum_image(self):
        x = np.array([[[9.8, 5, 5], [0.3, 5, 5], [1.5, 5, 5]]])   # H across the boundary
        self.assertAlmostEqual(float(uc.delta(x, 0, 1, 2, L)[0]), 0.5 - 1.2, places=12)

    def test_window_series_and_stats(self):
        with tempfile.TemporaryDirectory() as t:
            w, meta = make_window(t, start_delta=-0.7)
            row, ends, (steps, tfs, dlt) = uc.check_window(w, meta)
            out = os.path.join(t, "out", "E1_w-0.70.tsv")
            uc.write_delta(out, (steps, tfs, dlt))
            with open(out) as fh:
                lines = fh.read().splitlines()
        self.assertEqual(row["status"], "complete")
        self.assertEqual(steps.tolist(), list(range(1501)))
        exact = 2 * s_of(steps) - 2.5
        self.assertLess(float(np.abs(dlt - exact).max()), 1e-9)
        kept = exact[steps * 0.5 > 250.0]                    # steps 501-1500
        self.assertEqual(len(kept), 1000)
        self.assertEqual(row["delta_mean_A"], "%.4f" % kept.mean())
        self.assertEqual(row["delta_std_A"], "%.4f" % kept.std())
        self.assertEqual(row["delta_min_A"], "%.4f" % kept.min())
        self.assertEqual(row["delta_max_A"], "%.4f" % kept.max())
        self.assertEqual(row["delta_step0_A"], "-0.7000")
        self.assertEqual(row["delta0"], -0.7)
        self.assertIn("delta step0=start_delta", row["start"])
        self.assertEqual(lines[0], "step\ttime_fs\tdelta_A")
        self.assertEqual(lines[1], "0\t0.0\t-0.700000")
        self.assertEqual(lines[-1], "1500\t750.0\t0.700000")
        self.assertEqual(len(lines), 1502)

    def test_start_delta_mismatch_is_reported(self):
        with tempfile.TemporaryDirectory() as t:
            w, meta = make_window(t, start_delta=-0.701)
            row, _, _ = uc.check_window(w, meta)
        self.assertIn("delta step0-start_delta 1.0e-03 A", row["start"])

    def test_incomplete_window_has_no_series(self):
        with tempfile.TemporaryDirectory() as t:
            w, meta = make_window(t, start_delta=-0.7)
            write_part(w, range(590, 1400))                  # last step 1399 < STEPS
            row, ends, ser = uc.check_window(w, meta)
        self.assertEqual(row["status"], "incomplete")
        self.assertIsNone(ser)


if __name__ == "__main__":
    unittest.main()
