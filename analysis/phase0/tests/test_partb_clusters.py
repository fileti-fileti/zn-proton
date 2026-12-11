"""Unit tests for partb_clusters.py on a synthetic periodic cell (docs/phase0-event-audit.md,
Part B, cluster rule).

Run with the `analysis` env:  python -I -m unittest discover -s analysis/phase0/tests -v
"""
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import partb_clusters as pc  # noqa: E402
import partb_frames as pb  # noqa: E402

L = 20.0


def water(o, h1=(0.96, 0, 0), h2=(-0.24, 0.93, 0)):
    o = np.array(o, float)
    return [("O", o), ("H", o + h1), ("H", o + h2)]


def urea(o, a):
    """O at o, C along a*x (a = +1 or -1), NH2 groups in the xy plane."""
    o = np.array(o, float)
    c = o + (1.25 * a, 0, 0)
    n1, n2 = c + (0.65 * a, 1.15, 0), c + (0.65 * a, -1.15, 0)
    return [("O", o), ("C", c), ("N", n1), ("N", n2),
            ("H", n1 + (0.9 * a, 0.45, 0)), ("H", n1 + (-0.3 * a, 0.95, 0)),
            ("H", n2 + (0.9 * a, -0.45, 0)), ("H", n2 + (-0.3 * a, -0.95, 0))]


def cell(variant, extra_zn=False):
    """Atoms of a test cell; returns (symbols, positions, D, H, A, expected cluster atoms).

    Zn_D at x = 1.0 and the donor water at x = 19.0: bound through the boundary (2.0 Å).
    """
    parts = {}
    parts["donor"] = water((19.0, 10, 10), h1=(-0.96, 0, 0), h2=(0.24, 0.93, 0))  # H at 18.04
    parts["Zn_D"] = [("Zn", np.array([1.0, 10, 10]))]
    parts["W2"] = water((1.0, 12.05, 10))                  # Zn-O 2.05
    parts["U1"] = urea((3.1, 10, 10), +1)                  # Zn-O 2.10
    parts["Cl1"] = [("Cl", np.array([1.0, 7.75, 10]))]     # Zn-Cl 2.25
    parts["W4"] = water((10, 10, 10))                      # far
    parts["Cl2"] = [("Cl", np.array([10, 3, 3]))]          # far
    parts["Zn2"] = [("Zn", np.array([10, 16, 16]))]        # far
    if variant == "E1":
        parts["UA"] = urea((16.3, 10, 10), -1)             # H...O_A 1.74, δ = -0.78
        parts["W3"] = water((16.3, 10, 12.8), h1=(-0.96, 0, 0))   # O-O_A 2.8, > 3 from H
        want = ["donor", "Zn_D", "W2", "U1", "Cl1", "UA", "W3"]
        acc = ("UA", 0)
    else:
        parts["ClA"] = [("Cl", np.array([16.4, 10, 10]))]  # H...Cl 1.64, δ = -0.68
        parts["ZnA"] = [("Zn", np.array([14.15, 10, 10]))]  # Zn-Cl 2.25
        parts["W5"] = water((14.15, 12.2, 10))             # Zn_A-O 2.2
        want = ["donor", "Zn_D", "W2", "U1", "Cl1", "ClA", "ZnA", "W5"]
        acc = ("ClA", 0)
    if extra_zn:
        parts["Zn3"] = [("Zn", np.array([18.04, 12.0, 12.2]))]  # 2.97 from H, 3.13 from O_D
        want.append("Zn3")
    sym, x, index = [], [], {}
    for name, atoms in parts.items():
        index[name] = list(range(len(sym), len(sym) + len(atoms)))
        for s, p in atoms:
            sym.append(s)
            x.append(np.mod(p, L))
    x = np.array(x)
    D, H = index["donor"][0], index["donor"][1]
    A = index[acc[0]][acc[1]]
    return sym, x, D, H, A, sorted(a for n in want for a in index[n]), index


def frames_of(sym, x, D, H, A, shifts):
    """Frames as pb.read_frames gives them: the cell rigidly shifted and wrapped."""
    out = []
    for k, s in enumerate(shifts):
        y = np.mod(x + s, L)
        dl = (np.linalg.norm(pc.mic(y[H] - y[D], L)) - np.linalg.norm(pc.mic(y[H] - y[A], L)))
        kv = {"channel": "E9", "grid": "%+.2f" % (-0.7 + 0.2 * k), "window": "w-0.70",
              "step": str(1500 - k), "delta": "%.6f" % dl, "donor": str(D), "H": str(H),
              "acceptor": str(A), "cell": "%.4f" % L}
        out.append((kv, list(sym), y))
    return out


SHIFTS = [np.zeros(3), np.array([7.3, -4.1, 11.7])]


class TestClusters(unittest.TestCase):
    def test_e1_like(self):
        sym, x, D, H, A, want, idx = cell("E1")
        c = pc.cut_channel(frames_of(sym, x, D, H, A, SHIFTS))
        self.assertEqual(c["atoms"], want)
        self.assertEqual(c["charge"], 1)
        self.assertEqual(c["electrons"], 140)
        self.assertEqual(c["zn_acceptor"], [])
        self.assertEqual(c["notes"], [])
        reasons = {r[1]: r[5] for r in c["table"]}
        self.assertEqual(reasons[idx["W3"][0]], "within 3.0 A of acceptor atom")
        self.assertEqual(reasons[idx["U1"][0]], "Zn_D shell")
        # unwrapped: Zn_D 2.0 Å from O_D, not 18 Å, in both frames; same internal geometry
        k_zn, k_od = c["atoms"].index(idx["Zn_D"][0]), c["atoms"].index(D)
        p0, p1 = c["frames"][0][1], c["frames"][1][1]
        self.assertAlmostEqual(float(np.linalg.norm(p0[k_zn] - p0[k_od])), 2.0, places=9)
        d0 = np.sqrt(((p0[:, None] - p0[None]) ** 2).sum(-1))
        d1 = np.sqrt(((p1[:, None] - p1[None]) ** 2).sum(-1))
        self.assertLess(float(np.abs(d0 - d1).max()), 1e-9)
        self.assertAlmostEqual(c["frames"][0][2], -0.78, places=9)

    def test_e3_like_acceptor_zn_and_its_shell(self):
        sym, x, D, H, A, want, idx = cell("E3")
        c = pc.cut_channel(frames_of(sym, x, D, H, A, SHIFTS))
        self.assertEqual(c["atoms"], want)
        self.assertEqual(c["zn_acceptor"], idx["ZnA"])
        self.assertEqual(c["charge"], 2)
        self.assertEqual(c["electrons"], 154)
        reasons = {r[1]: r[5] for r in c["table"]}
        self.assertEqual(reasons[idx["W5"][0]], "Zn_A shell")
        self.assertEqual(reasons[idx["ZnA"][0]], "Zn_A")

    def test_bare_zn_is_reported(self):
        sym, x, D, H, A, want, idx = cell("E1", extra_zn=True)
        c = pc.cut_channel(frames_of(sym, x, D, H, A, SHIFTS))
        self.assertEqual(c["atoms"], want)
        self.assertEqual(len(c["notes"]), 1)
        self.assertIn("without its shell", c["notes"][0])

    def test_hydroxide_stops(self):
        sym, x, D, H, A, _, idx = cell("E1")
        drop = idx["W4"][2]
        keep = [i for i in range(len(sym)) if i != drop]
        sym2, x2 = [sym[i] for i in keep], x[keep]
        with self.assertRaises(ValueError):
            pc.cut_channel(frames_of(sym2, x2, D, H, A - (A > drop), SHIFTS))

    def test_donor_not_water_stops(self):
        sym, x, D, H, A, _, idx = cell("E1")
        with self.assertRaises(ValueError):
            pc.cut_channel(frames_of(sym, x, idx["U1"][0], H, A, SHIFTS))

    def test_written_files(self):
        sym, x, D, H, A, want, _ = cell("E3")
        c = pc.cut_channel(frames_of(sym, x, D, H, A, SHIFTS))
        with tempfile.TemporaryDirectory() as t:
            files = pc.write_channel(t, c)
            back = pb.read_frames(files[0])
            with open(files[1]) as fh:
                rows = fh.read().splitlines()
        self.assertEqual(len(back), 2)
        self.assertEqual(back[0][0]["charge"], "2")
        self.assertEqual(len(back[0][1]), len(want))
        self.assertEqual(rows[0].split("\t"), list(pc.ATOMS_COLS))
        self.assertEqual(len(rows), len(want) + 1)


if __name__ == "__main__":
    unittest.main()
