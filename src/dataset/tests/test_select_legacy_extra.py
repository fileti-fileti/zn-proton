"""select_legacy_extra.py on synthetic runs (stdlib only).

Run: python3 -I -m unittest discover -s src/dataset/tests
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import build_dataset as bd  # noqa: E402
import select_legacy_extra as se  # noqa: E402
from check_labels import read_xyz  # noqa: E402
from test_build_dataset import geom, make_run  # noqa: E402

TRAIN = [1, 2, 3, 4, 6, 7, 9]


class Extra(unittest.TestCase):
    def setUp(self):  # labels at snapshots 3, 5, ..., 13; AIMD 1..14, time = 0.5 x snapshot
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "legacy")
        for t, n, _ in bd.RUNS:
            make_run(self.root, t, n)
        self.saved = se.git_state
        se.git_state = lambda: ("c0ffee", False)
        self.addCleanup(self.restore)

    def restore(self):
        se.git_state = self.saved

    def run_main(self, start, end, every, *more):
        out = os.path.join(self.tmp.name, "x")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = se.main(["--root", self.root, "--start", start, "--end", end, "--every", every,
                          "--procs", "1", "--out", out] + list(more))
        return rc, out, buf.getvalue()

    def test_frames_of_training_runs_only(self):
        rc, out, text = self.run_main("6.0", "7.0", "1.0")   # snapshots 12 and 14
        self.assertEqual(rc, 0, text)
        got = read_xyz(os.path.join(out, "frames.xyz"))
        want = [geom(n, s) for n in TRAIN for s in (12, 14)]
        self.assertEqual(len(got), len(want))
        for k, w in enumerate(want, start=1):
            self.assertIn("i = %8d," % k, got[k][0])
            for a, b in zip(got[k][1], w):
                self.assertEqual(a[0], b[0])
                self.assertAlmostEqual(a[1], b[1], 9)
        self.assertIn("500 K set-9: frames 13-14", text)

    def test_frames_of_test_runs_only(self):
        rc, out, text = self.run_main("6.0", "7.0", "1.0", "--split", "test")
        self.assertEqual(rc, 0, text)
        got = read_xyz(os.path.join(out, "frames.xyz"))
        want = [geom(n, s) for n in (5, 8, 10) for s in (12, 14)]
        self.assertEqual(len(got), len(want))
        for k, w in enumerate(want, start=1):
            for a, b in zip(got[k][1], w):
                self.assertAlmostEqual(a[1], b[1], 9)
        with open(os.path.join(out, "manifest.tsv")) as fh:
            self.assertEqual({row.split("\t")[3] for row in list(fh)[1:]}, {"test"})

    def test_labelled_frame_refused(self):
        rc, out, text = self.run_main("6.5", "6.5", "1.0")   # snapshot 13 has a label
        self.assertEqual(rc, 1)
        self.assertIn("repeats a labelled", text)
        self.assertFalse(os.path.exists(out))

    def test_missing_time_refused(self):
        self.assertEqual(self.run_main("7.0", "9.0", "1.0")[0], 1)
        with self.assertRaises(ValueError):
            se.times(0.0, 1.0, 0.3)


if __name__ == "__main__":
    unittest.main()
