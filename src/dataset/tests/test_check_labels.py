"""check_labels.py: per-job checks on a synthetic REFTRAJ label job (stdlib only).

Run: python3 -I -m unittest discover -s src/dataset/tests
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import check_labels as cl  # noqa: E402
from select_frames import sha256  # noqa: E402

SYM = ("O", "H", "H")


def coords(k):
    return [(s, 0.1 * k + j, 0.2 * j, -0.3 * k) for j, s in enumerate(SYM)]


def xyz_block(i, atoms):
    lines = ["%5d" % len(atoms), " i = %8d, time = %12.3f, E = %20.10f" % (i, 0.5 * i, -1.0)]
    lines += ["  %s %20.10f %20.10f %20.10f" % a for a in atoms]
    return "\n".join(lines) + "\n"


def make_job(root, first=2, last=4, stride=1, ntraj=5):
    """A source trajectory (comments i = 1..ntraj) and a job dir with CP2K-like outputs."""
    traj = os.path.join(root, "frames.xyz")
    with open(traj, "w") as fh:
        fh.write("".join(xyz_block(k, coords(k)) for k in range(1, ntraj + 1)))
    want = list(range(first, last + 1, stride))
    d = os.path.join(root, "job")
    os.makedirs(d)
    with open(os.path.join(d, "job.json"), "w") as fh:
        json.dump({"traj": traj, "traj_sha256": sha256(traj), "first": first, "last": last,
                   "stride": stride, "nframes": len(want)}, fh)
    labels = [first] + want[1:]       # row 1 = FIRST_SNAPSHOT, then "i =" of the source frame
    with open(os.path.join(d, "REFTRAJ-1.ener"), "w") as fh:
        fh.write("#     Step Nr.          Time[fs]        Kin.[a.u.]          Temp[K]"
                 "            Pot.[a.u.]        Cons Qty[a.u.]        UsedTime[s]\n")
        for n, s in enumerate(labels):
            fh.write("%10d %19.6f %19.9f %19.9f %19.9f %19.9f %19.9f\n"
                     % (s, 0.5 * (n + 1), 0, 0, -1.0 - n, 0, 600.0 if n == 0 else 100.0 + n))
    with open(os.path.join(d, "REFTRAJ-pos-1.xyz"), "w") as fh:
        fh.write("".join(xyz_block(n + 1, coords(p)) for n, p in enumerate(want)))
    with open(os.path.join(d, "REFTRAJ-frc-1.xyz"), "w") as fh:
        for p in want:
            fh.write("\n ATOMIC FORCES in [a.u.]\n\n # Atom   Kind   Element"
                     "          X              Y              Z\n")
            for j, s in enumerate(SYM):
                fh.write("%7d %6d %6s %16.8f %14.8f %14.8f\n" % (j + 1, j + 1, s, 0.01, -0.02, 0.0))
            fh.write(" SUM OF ATOMIC FORCES          0.03 -0.06 0.00 0.067\n")
    with open(os.path.join(d, "REFTRAJ.out"), "w") as fh:
        for p in want:
            fh.write(" ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:            -1.000000\n")
        fh.write("  **** **** ******  **  PROGRAM ENDED AT                 2026-12-09 08:48:10\n")
    with open(os.path.join(d, "commit_at_start.txt"), "w") as fh:
        fh.write("2026-12-09 08:03:37 job 1 on n12, generated at commit abc\n")
    return d


def edit(path, old, new):
    with open(path) as fh:
        text = fh.read()
    assert old in text, (path, old)
    with open(path, "w") as fh:
        fh.write(text.replace(old, new, 1))


def append(path, text):
    with open(path, "a") as fh:
        fh.write(text)


class CheckLabels(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = make_job(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, d=None):
        ok, lines = cl.check_job(d or self.d)
        return ok, "\n".join(lines)

    def test_good_job_passes(self):
        ok, text = self.check()
        self.assertTrue(ok, text)
        self.assertIn("host n12", text)
        self.assertIn("stress tensor printed: no", text)

    def test_stride_passes(self):
        with tempfile.TemporaryDirectory() as t:
            ok, lines = cl.check_job(make_job(t, first=1, last=5, stride=2))
        self.assertTrue(ok, "\n".join(lines))

    def test_missing_frame_fails(self):
        p = os.path.join(self.d, "REFTRAJ-1.ener")
        with open(p) as fh:
            rows = fh.readlines()
        with open(p, "w") as fh:
            fh.writelines(rows[:-1])
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL frames labelled", text)

    def test_shifted_position_fails(self):
        edit(os.path.join(self.d, "REFTRAJ-pos-1.xyz"), "%20.10f" % 0.3, "%20.10f" % 0.3001)
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL positions = input frames", text)

    def test_wrong_element_in_forces_fails(self):
        edit(os.path.join(self.d, "REFTRAJ-frc-1.xyz"), "     O ", "    Zn ")
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL force blocks", text)

    def test_wrong_step_label_fails(self):
        edit(os.path.join(self.d, "REFTRAJ-1.ener"), "\n         3 ", "\n         7 ")
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL .ener step labels", text)

    def test_scf_not_converged_fails(self):
        append(os.path.join(self.d, "REFTRAJ.out"), "  *** SCF run NOT converged ***\n")
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL SCF", text)

    def test_no_program_ended_fails(self):
        edit(os.path.join(self.d, "REFTRAJ.out"), "PROGRAM ENDED", "PROGRAM RUNNING")
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL PROGRAM ENDED", text)

    def test_changed_source_fails(self):
        with open(os.path.join(self.tmp.name, "frames.xyz"), "a") as fh:
            fh.write(" ")
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL source trajectory sha256", text)

    def test_truncated_positions_fail_without_crash(self):
        p = os.path.join(self.d, "REFTRAJ-pos-1.xyz")
        with open(p) as fh:
            text = fh.read()
        with open(p, "w") as fh:
            fh.write(text[:len(text) - 30])
        ok, text = self.check()
        self.assertFalse(ok)
        self.assertIn("FAIL", text)

    def test_stress_is_reported_not_failed(self):
        append(os.path.join(self.d, "REFTRAJ.out"), " STRESS| Analytical stress tensor [GPa]\n")
        ok, text = self.check()
        self.assertTrue(ok, text)
        self.assertIn("stress tensor printed: yes", text)


if __name__ == "__main__":
    unittest.main()
