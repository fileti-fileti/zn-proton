"""make_label_jobs.py: input substitution, frame extraction, job scripts (stdlib only).

Run: python3 -I -m unittest discover -s src/dataset/tests
"""
import difflib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import make_label_jobs as mj  # noqa: E402

TEMPLATE = """&GLOBAL
  PROJECT REFTRAJ
  RUN_TYPE MD
&END GLOBAL
&MOTION
  &MD
    ENSEMBLE REFTRAJ
    STEPS 2500
    TIMESTEP 0.5

&REFTRAJ
  TRAJ_FILE_NAME PRODUCTION-pos-1.xyz
  FIRST_SNAPSHOT 1001
  LAST_SNAPSHOT 5999
  STRIDE 2
  EVAL ENERGY_FORCES
&END REFTRAJ
  &END MD
&END MOTION
"""


def write_traj(path, nframes, sym=("O", "H")):
    with open(path, "w") as fh:
        for k in range(1, nframes + 1):
            fh.write("%d\n i = %8d, time = %12.3f, E = %20.10f\n" % (len(sym), k, 0.5 * k, -1.0))
            for j, s in enumerate(sym):
                fh.write("  %s %14.8f %14.8f %14.8f\n" % (s, k, j, 0.0))


class InputTest(unittest.TestCase):
    def test_five_lines_replaced(self):
        out, n = mj.make_input(TEMPLATE, "/abs/frames.xyz", 21, 40, 1)
        self.assertEqual(n, 20)
        diff = [l for l in difflib.unified_diff(TEMPLATE.splitlines(), out.splitlines(),
                                                lineterm="", n=0)
                if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        self.assertEqual(len(diff), 10)
        for line in ("    STEPS 20", "  TRAJ_FILE_NAME /abs/frames.xyz", "  FIRST_SNAPSHOT 21",
                     "  LAST_SNAPSHOT 40", "  STRIDE 1"):
            self.assertIn(line, out.splitlines())
        self.assertIn("  EVAL ENERGY_FORCES", out.splitlines())

    def test_stride_frame_count(self):
        _, n = mj.make_input(TEMPLATE, "t.xyz", 1001, 1009, 2)
        self.assertEqual(n, 5)

    def test_missing_or_repeated_key_fails(self):
        with self.assertRaises(ValueError):
            mj.make_input(TEMPLATE.replace("  STRIDE 2\n", ""), "t.xyz", 1, 2, 1)
        with self.assertRaises(ValueError):
            mj.make_input(TEMPLATE + "  STRIDE 3\n", "t.xyz", 1, 2, 1)

    @unittest.skipUnless(os.path.exists(mj.TEMPLATE), "legacy template not on this machine")
    def test_legacy_template_only_five_lines_change(self):
        with open(mj.TEMPLATE) as fh:
            legacy = fh.read()
        out, _ = mj.make_input(legacy, "/x/frames.xyz", 1, 20, 1)
        changed = [l for l in difflib.unified_diff(legacy.splitlines(), out.splitlines(),
                                                   lineterm="", n=0)
                   if l.startswith("-") and not l.startswith("---")]
        self.assertEqual(sorted(l[1:].split()[0] for l in changed), sorted(mj.KEYS))


class TrajTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.traj = os.path.join(self.tmp.name, "frames.xyz")
        write_traj(self.traj, 30)

    def tearDown(self):
        self.tmp.cleanup()

    def test_count_and_frame(self):
        self.assertEqual(mj.count_frames(self.traj), 30)
        atoms = mj.frame_atoms(self.traj, 21)
        self.assertEqual(atoms[0].split(), ["O", "21.00000000", "0.00000000", "0.00000000"])
        self.assertEqual(len(atoms), 2)
        with self.assertRaises(ValueError):
            mj.frame_atoms(self.traj, 31)


class ScriptTest(unittest.TestCase):
    def test_n12(self):
        s = mj.submit_script("n12", "lab1-20", None, "abc", "cp2k/x", 20)
        self.assertIn("#SBATCH --nodelist=n12", s)
        self.assertIn("#SBATCH --ntasks=112", s)
        self.assertIn("#SBATCH --partition=EPYC_9734", s)
        self.assertIn("module load cp2k/x", s)
        self.assertIn("of 20", s)
        self.assertNotIn("taskset", s)

    def test_amd_pool_and_pinned(self):
        s = mj.submit_script("amd", "lab21-40", None, "abc", "cp2k/x", 20)
        self.assertIn("#SBATCH --exclude=n[01-06],n08", s)
        self.assertIn("#SBATCH --exclusive", s)
        self.assertIn("taskset -c 0-$((nc - 1)) mpirun -np $nc", s)
        p = mj.submit_script("amd", "lab21-40", "n10", "abc", "cp2k/x", 20)
        self.assertIn("#SBATCH --nodelist=n10", p)
        self.assertNotIn("--exclude", p)


if __name__ == "__main__":
    unittest.main()
