"""Unit tests for q0a_audit.py on synthetic data (docs/phase0-event-audit.md, Part A).

Run with the `analysis` env:  python -I -m unittest discover -s analysis/phase0/tests -v
"""
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import q0a_audit as q  # noqa: E402

DT = 0.5  # fs, as in the legacy AIMD


def series(spec):
    """[(host, n_frames), ...] -> host series and times at DT."""
    s = np.concatenate([np.full(n, h) for h, n in spec])
    return s, np.arange(len(s)) * DT


class TestEvents(unittest.TestCase):
    def test_150fs_change_counts_and_return_counts_separately(self):
        s, t = series([(0, 1000), (1, 301), (0, 1000)])   # 301 frames = 150 fs
        ev, stable = q.detect_events(s, t, 0, 100.0)
        self.assertEqual(ev, [(1000, 0, 1), (1301, 1, 0)])
        self.assertTrue((stable[1000:1301] == 1).all() and stable[-1] == 0)

    def test_50fs_change_is_not_an_event(self):
        s, t = series([(0, 1000), (1, 101), (0, 1000)])   # 50 fs
        ev, stable = q.detect_events(s, t, 0, 100.0)
        self.assertEqual(ev, [])
        self.assertTrue((stable == 0).all())

    def test_exactly_tau_counts(self):
        s, t = series([(0, 10), (1, 201), (0, 10)])       # span 200 * 0.5 = 100 fs
        self.assertEqual(len(q.detect_events(s, t, 0, 100.0)[0]), 1)

    def test_rattling_is_not_an_event(self):
        s = np.tile([0, 1], 2000)
        t = np.arange(len(s)) * DT
        self.assertEqual(q.detect_events(s, t, 0, 100.0)[0], [])

    def test_hop_to_third_host_after_short_excursion(self):
        s, t = series([(0, 100), (1, 20), (2, 400)])
        ev, _ = q.detect_events(s, t, 0, 100.0)
        self.assertEqual(ev, [(120, 0, 2)])

    def test_change_at_run_end_shorter_than_tau_is_not_counted(self):
        s, t = series([(0, 1000), (1, 150)])
        self.assertEqual(q.detect_events(s, t, 0, 100.0)[0], [])


class TestGeometry(unittest.TestCase):
    L = 10.0

    def test_pbc_crossing_keeps_host(self):
        # O at x = 0.2; H moves from x = 9.6 to 0.9 across the boundary; a second O
        # sits at the box centre. The host must stay the first O in every frame.
        heavy = np.array([[0.2, 5.0, 5.0], [5.0, 5.0, 5.0]])
        hosts = []
        for x in np.linspace(9.6, 10.9, 14):
            h = np.array([[x % self.L, 5.0, 5.0]])
            hosts.append(int(q.dist(h, heavy, self.L).argmin(1)[0]))
        self.assertEqual(set(hosts), {0})
        s = np.array(hosts)
        self.assertEqual(q.detect_events(s, np.arange(len(s)) * DT, 0, 0.0)[0], [])

    def test_topology_urea_water_zncl2(self):
        L = 20.0
        sym = ["C", "O", "N", "N", "H", "H", "H", "H",          # urea
               "O", "H", "H",                                   # water
               "Zn", "Cl", "Cl"]
        x = np.array([
            [5.00, 5.00, 5.00], [5.00, 5.00, 6.25],             # C, O
            [6.15, 5.00, 4.33], [3.85, 5.00, 4.33],             # N, N
            [7.03, 5.00, 4.83], [6.15, 5.00, 3.33],             # H on N1
            [2.97, 5.00, 4.83], [3.85, 5.00, 3.33],             # H on N2
            [12.0, 12.0, 12.0], [12.96, 12.0, 12.0], [11.76, 12.93, 12.0],
            [15.0, 15.0, 2.0], [15.0, 15.0, 4.2], [15.0, 15.0, 19.8]])
        topo = q.topology(sym, x, L)
        self.assertEqual(topo["O"][topo["o_is_urea"]].tolist(), [1])
        self.assertEqual(topo["O"][~topo["o_is_urea"]].tolist(), [8])
        self.assertEqual(topo["ref_host"].tolist(), [2, 2, 3, 3, 8, 8])
        self.assertEqual(topo["ref_c"], {1: 0, 2: 0, 3: 0})

    def test_topology_rejects_a_broken_water(self):
        L = 20.0
        sym = ["O", "H", "H", "O"]
        x = np.array([[5, 5, 5], [5.96, 5, 5], [8, 8, 8], [8.5, 8.5, 8.9]], dtype=float)
        with self.assertRaises(ValueError):
            q.topology(sym, x, L)


class TestReader(unittest.TestCase):
    def _write(self, frames):
        fd, path = tempfile.mkstemp(suffix=".xyz")
        with os.fdopen(fd, "w") as fh:
            for step, x in frames:
                fh.write("     2\n i =     %d, time =     %.3f, E = -1.0\n" % (step, step * DT))
                fh.write("  O  %.3f 0.0 0.0\n  H  %.3f 0.0 0.0\n" % (x, x + 0.96))
        self.addCleanup(os.remove, path)
        return path

    def test_restart_overlap_keeps_later_copy(self):
        path = self._write([(1, 1.0), (2, 2.0), (3, 3.0), (2, 20.0), (3, 30.0), (4, 4.0)])
        sym, steps, times, pos, info = q.read_xyz(path)
        self.assertEqual(steps.tolist(), [1, 2, 3, 4])
        self.assertEqual(pos[1:3, 0, 0].tolist(), [20.0, 30.0])
        self.assertEqual(info["repeated_steps_replaced"], 2)
        self.assertEqual(info["gaps"], 0)
        self.assertEqual(times.tolist(), [0.5, 1.0, 1.5, 2.0])

    def test_gap_and_truncated_frame(self):
        path = self._write([(1, 1.0), (2, 2.0), (5, 5.0)])
        with open(path, "a") as fh:
            fh.write("     2\n i =     6, time =     3.000, E = -1.0\n  O  1.0 0.0 0.0\n")
        _, steps, _, _, info = q.read_xyz(path)
        self.assertEqual(steps.tolist(), [1, 2, 5])
        self.assertEqual(info["gaps"], 1)
        self.assertTrue(info["truncated_last_frame"])


class TestLabelledFrames(unittest.TestCase):
    def test_reftraj_read_in_file_order_with_zero_times(self):
        fd, path = tempfile.mkstemp(suffix=".xyz")
        with os.fdopen(fd, "w") as fh:
            for step, x in ((1001, 3.0), (1002, 1.0), (1002, 2.0)):
                fh.write("     2\n i =     %d, time =     0.000, E = -1.0\n" % step)
                fh.write("  O  %.3f 0.0 0.0\n  H  %.3f 0.0 0.0\n" % (x, x + 0.96))
        self.addCleanup(os.remove, path)
        _, steps, times, pos, info = q.read_xyz(path, by_step=False)
        self.assertIsNone(steps)
        self.assertEqual(pos[:, 0, 0].tolist(), [3.0, 1.0, 2.0])
        self.assertEqual(info["frames_read"], 3)

    def test_match_frames_by_coordinates_modulo_cell(self):
        L = 10.0
        rng = np.random.default_rng(0)
        full = rng.uniform(0, L, size=(50, 6, 3))
        sub = full[[7, 3, 7]].copy()
        sub[1] += np.array([L, 0.0, -L])          # same frame, other periodic image
        stranger = rng.uniform(0, L, size=(1, 6, 3))
        m = q.match_frames(np.concatenate([sub, stranger]), full, L)
        self.assertEqual(m.tolist(), [7, 3, 7, -1])


class TestCutoff(unittest.TestCase):
    def test_first_minimum_between_shells(self):
        edges = np.arange(0.0, q.GR_MAX + q.GR_BIN / 2, q.GR_BIN)
        r = 0.5 * (edges[1:] + edges[:-1])
        counts = (1000 * np.exp(-((r - 2.1) / 0.08) ** 2)
                  + 400 * np.exp(-((r - 3.9) / 0.2) ** 2)) * r ** 2
        rpk, rmin = q.first_minimum(edges, counts)
        self.assertAlmostEqual(rpk, 2.1, delta=0.03)
        self.assertTrue(2.4 < rmin < 3.7)

    def test_no_peak_gives_zero_cutoff(self):
        edges = np.arange(0.0, q.GR_MAX + q.GR_BIN / 2, q.GR_BIN)
        self.assertEqual(q.first_minimum(edges, np.zeros(len(edges) - 1))[1], 0.0)


if __name__ == "__main__":
    unittest.main()
