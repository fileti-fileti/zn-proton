"""label_map.py: frame -> job map on a synthetic label set (stdlib only).

Run: python3 -I -m unittest discover -s src/dataset/tests
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import label_map as lm  # noqa: E402
from select_frames import sha256  # noqa: E402
from test_check_labels import SYM, coords, edit, xyz_block  # noqa: E402


def make_set(root, ntraj, jobs):
    """A source trajectory (i = 1..ntraj) and SETDIR/jobs/<name>/ with CP2K-like outputs.

    jobs: [(name, first, last, n)]: frames first..last asked, the first n labelled; if
    n < last - first + 1 the job stops on "SCF run NOT converged" (no PROGRAM ENDED).
    """
    traj = os.path.join(root, "frames.xyz")
    with open(traj, "w") as fh:
        fh.write("".join(xyz_block(k, coords(k)) for k in range(1, ntraj + 1)))
    for jid, (name, first, last, n) in enumerate(jobs, start=100):
        want = list(range(first, last + 1))
        done = want[:n]
        d = os.path.join(root, "jobs", name)
        os.makedirs(d)
        with open(os.path.join(d, "job.json"), "w") as fh:
            json.dump({"traj": traj, "traj_sha256": sha256(traj), "traj_frames": ntraj,
                       "first": first, "last": last, "stride": 1, "nframes": len(want)}, fh)
        with open(os.path.join(d, "REFTRAJ-1.ener"), "w") as fh:
            fh.write("#     Step Nr.  Time[fs]  Kin.[a.u.]  Temp[K]  Pot.[a.u.]  Cons Qty[a.u.]"
                     "  UsedTime[s]\n")
            for k, s in enumerate(([first] + done[1:])[:n]):
                fh.write("%10d %19.6f %19.9f %19.9f %19.9f %19.9f %19.9f\n"
                         % (s, 0.5 * (k + 1), 0, 0, -1.0 - k, 0, 100.0))
        with open(os.path.join(d, "REFTRAJ-pos-1.xyz"), "w") as fh:
            fh.write("".join(xyz_block(k + 1, coords(p)) for k, p in enumerate(done)))
        with open(os.path.join(d, "REFTRAJ-frc-1.xyz"), "w") as fh:
            for p in done:
                fh.write("\n ATOMIC FORCES in [a.u.]\n\n # Atom   Kind   Element"
                         "          X              Y              Z\n")
                for j, s in enumerate(SYM):
                    fh.write("%7d %6d %6s %16.8f %14.8f %14.8f\n" % (j + 1, j + 1, s, 0.01, 0, 0))
                fh.write(" SUM OF ATOMIC FORCES          0.03 0.00 0.00 0.03\n")
        with open(os.path.join(d, "REFTRAJ.out"), "w") as fh:
            fh.write(" ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:   -1.000000\n" * n)
            fh.write("  *** SCF run NOT converged ***\n" if n < len(want)
                     else "  **** PROGRAM ENDED AT   2026-12-10 23:00:00\n")
        with open(os.path.join(d, "commit_at_start.txt"), "w") as fh:
            fh.write("2026-12-10 20:19:13 job %d on n12, generated at commit abc\n" % jid)
    return root


# A failed job (1-6 stops at frame 4), its rerun (4-6) and a full job (7-10).
GOOD = [("f01-06", 1, 6, 3), ("f04-06", 4, 6, 3), ("f07-10", 7, 10, 4)]


class LabelMap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, jobs=GOOD, ntraj=10):
        make_set(self.root, ntraj, jobs)
        return lm.build_map(self.root)

    def test_ranges(self):
        self.assertEqual(lm.ranges([5, 1, 2, 3, 9, 10]), "1-3, 5, 9-10")
        self.assertEqual(lm.ranges([]), "none")

    def test_failed_job_and_rerun_give_one_job_per_frame(self):
        rows, report, errors, src = self.build()
        self.assertEqual(errors, [])
        self.assertEqual([r[0] for r in rows], list(range(1, 11)))
        by = {r[0]: r[1:] for r in rows}
        self.assertEqual(by[3], ("jobs/f01-06", "100", 3, 3))
        self.assertEqual(by[4], ("jobs/f04-06", "101", 1, 4))   # row 1 = FIRST_SNAPSHOT
        self.assertEqual(by[10], ("jobs/f07-10", "102", 4, 10))
        self.assertIn("SCF stop at frame 4", report[0])
        self.assertEqual(src[2], 10)

    def test_missing_frames_fail(self):
        rows, report, errors, _ = self.build(jobs=[GOOD[0], GOOD[2]])
        self.assertEqual(errors, ["frames not labelled: 4-6"])

    def test_frame_in_two_jobs_fails(self):
        _, _, errors, _ = self.build(jobs=GOOD + [("f10-10", 10, 10, 1)])
        self.assertEqual(errors, ["frames labelled by more than one job: 10"])

    def test_partial_job_without_scf_failure_fails(self):
        make_set(self.root, 10, GOOD)
        edit(os.path.join(self.root, "jobs", "f01-06", "REFTRAJ.out"),
             "*** SCF run NOT converged ***", "PROGRAM ENDED")
        _, _, errors, _ = lm.build_map(self.root)
        self.assertIn("no 'SCF run NOT converged'", errors[0])
        self.assertIn("frames not labelled: 1-3", errors[-1])

    def test_counts_that_differ_fail(self):
        make_set(self.root, 10, GOOD)
        p = os.path.join(self.root, "jobs", "f07-10", "REFTRAJ-1.ener")
        with open(p) as fh:
            lines = fh.readlines()
        with open(p, "w") as fh:
            fh.writelines(lines[:-1])
        _, _, errors, _ = lm.build_map(self.root)
        self.assertIn("jobs/f07-10: ValueError: .ener 3, forces 4", errors[0])

    def test_shifted_position_fails(self):
        make_set(self.root, 10, GOOD)
        edit(os.path.join(self.root, "jobs", "f04-06", "REFTRAJ-pos-1.xyz"),
             "%20.10f" % -1.5, "%20.10f" % -1.5001)
        _, _, errors, _ = lm.build_map(self.root)
        self.assertIn("jobs/f04-06: ValueError: positions differ", errors[0])

    def test_wrong_step_label_fails(self):
        make_set(self.root, 10, GOOD)
        edit(os.path.join(self.root, "jobs", "f07-10", "REFTRAJ-1.ener"),
             "\n         9 ", "\n         3 ")
        _, _, errors, _ = lm.build_map(self.root)
        self.assertIn(".ener row 3: step 3, expected 9", errors[0])

    def test_changed_source_raises(self):
        make_set(self.root, 10, GOOD)
        with open(os.path.join(self.root, "frames.xyz"), "a") as fh:
            fh.write(" ")
        with self.assertRaises(ValueError):
            lm.build_map(self.root)

    def test_tsv(self):
        rows, _, errors, _ = self.build()
        p = os.path.join(self.root, "map.tsv")
        lm.write_tsv(p, rows, ["commit abc"])
        with open(p) as fh:
            lines = fh.read().splitlines()
        self.assertEqual(lines[0], "# commit abc")
        self.assertEqual(lines[1], "frame\tjob_dir\tjob_id\trow\tstep")
        self.assertEqual(lines[5], "4\tjobs/f04-06\t101\t1\t4")
        self.assertEqual(len(lines), 12)

    def test_main_report_exit_codes(self):
        make_set(self.root, 10, GOOD[:2])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lm.main([self.root])
        self.assertEqual(code, 1)
        self.assertIn("FAIL frames not labelled: 7-10", out.getvalue())


if __name__ == "__main__":
    unittest.main()
