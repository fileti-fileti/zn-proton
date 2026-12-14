"""read_tests.py on a synthetic job dir (stdlib only).

Run: python3 -I -m unittest discover -s src/partb/tests
"""
import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import read_tests as rt  # noqa: E402

ENDED = """ GLOBAL| Total number of message passing processes                           112
 PW_GRID|   Bounds   1           -187     187                Points:         375
 PW_GRID|   Bounds   1           -112     112                Points:         225
  *** SCF run converged in    27 steps ***
  outer SCF loop converged in   2 iterations or  127 steps
 ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:             -274.344348648556036
 MEMORY| Estimated peak process memory [MiB]                                 779
 MEMORY| Estimated peak process memory [MiB]                                 812
 ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:             ****
  **** **** ******  **  PROGRAM ENDED AT                 2026-12-12 11:06:31.204
"""
ABORT = """ GLOBAL| Total number of message passing processes                           112
 [ABORT] Index out of range in wavelet solver.
"""
RUNNING = """ GLOBAL| Total number of message passing processes                            48
  Leaving inner SCF loop after reaching   100 steps.
"""


class ReadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        names = ["a.inp", "b.inp", "c.inp", "d.inp"]
        with open(os.path.join(self.d, "submit.sh"), "w") as fh:
            fh.write("rc_all=0\nfor inp in %s; do\n  echo\ndone\n" % " ".join(names))
        with open(os.path.join(self.d, "commit_at_start.txt"), "w") as fh:
            fh.write("2026-12-12 10:47:37 job 1 on n12, generated at commit x\n"
                     "2026-12-12 10:47:39 start a.inp\n"
                     "2026-12-12 10:49:51 a.inp exit 0 wall 132 s\n"
                     "2026-12-12 10:49:51 start b.inp\n"
                     "2026-12-12 10:50:08 b.inp exit 1 wall 17 s\n"
                     "2026-12-12 10:50:08 start c.inp\n")
        for name, text in (("a.out", ENDED), ("b.out", ABORT), ("c.out", RUNNING)):
            with open(os.path.join(self.d, name), "w") as fh:
                fh.write(text)

    def tearDown(self):
        self.tmp.cleanup()

    def test_rows(self):
        rows = {r["input"]: r for r in rt.summarise(self.d)}
        self.assertEqual([r for r in rows], ["a.inp", "b.inp", "c.inp", "d.inp"])
        a = rows["a.inp"]
        self.assertEqual((a["status"], a["exit"], a["wall_s"], a["scf"]), ("ended", "0", "132", "converged"))
        self.assertEqual(a["energy_Ha"], "****")            # the last ENERGY line, verbatim
        self.assertEqual((a["peak_mem_MiB"], a["grid_points"], a["ranks"]), ("812", "375", "112"))
        self.assertEqual(a["out_sha256"], hashlib.sha256(ENDED.encode()).hexdigest())
        self.assertEqual(a["out_bytes"], str(len(ENDED.encode())))
        b = rows["b.inp"]
        self.assertEqual((b["status"], b["exit"], b["scf"], b["energy_Ha"]), ("abort", "1", "unknown", ""))
        c = rows["c.inp"]
        self.assertEqual((c["status"], c["exit"], c["wall_s"], c["ranks"]), ("incomplete", "", "", "48"))
        d = rows["d.inp"]
        self.assertEqual((d["status"], d["out_sha256"]), ("not_run", ""))

    def test_not_converged(self):
        with open(os.path.join(self.d, "a.out"), "a") as fh:
            fh.write("  *** SCF run NOT converged ***\n")
        self.assertEqual(rt.summarise(self.d)[0]["scf"], "not_converged")

    def test_write_and_refuse(self):
        self.assertEqual(rt.main([self.d]), 0)
        with open(os.path.join(self.d, "summary.tsv")) as fh:
            lines = fh.read().splitlines()
        self.assertEqual(lines[0].split("\t"), list(rt.COLUMNS))
        self.assertEqual(len(lines), 5)
        self.assertEqual(rt.main([self.d]), 1)               # exists: refused
        self.assertEqual(rt.main([self.d, "--force"]), 0)

    def test_bad_submit(self):
        with open(os.path.join(self.d, "submit.sh"), "w") as fh:
            fh.write("echo nothing\n")
        self.assertEqual(rt.main([self.d]), 1)


if __name__ == "__main__":
    unittest.main()
