"""make_train_job.py on a toy split and model (stdlib only; nothing is submitted).

Run: python3 -I -m unittest discover -s src/train/tests
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import make_train_job as mj  # noqa: E402
from select_frames import sha256  # noqa: E402

MACHINE = {"name": "sdumont", "partitions": ["sequana_gpu"],
           "python": {"conda_sh": "/c/conda.sh", "envs": ["/c/mace_env"]}}


class MakeJob(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, saved = os.path.realpath(tmp.name), mj.git_state
        self.dirty = False
        mj.git_state = lambda: ("c0ffee", self.dirty)
        self.addCleanup(setattr, mj, "git_state", saved)
        for d, names in (("split", ("train.xyz", "valid.xyz")), ("found", ("m.model",))):
            os.makedirs(self.path(d))
            for n in names:
                with open(self.path(d, n), "w") as fh:
                    fh.write(n)
            with open(self.path(d, "sha256sums.txt"), "w") as fh:
                fh.writelines("%s  %s\n" % (sha256(self.path(d, n)), n) for n in names)
        os.makedirs(self.path("e0s"))
        self.shift([self.path("split", "train.xyz"), self.path("split", "valid.xyz"),
                    self.path("found", "m.model")])

    def path(self, *p):
        return os.path.join(self.tmp, *p)

    def shift(self, inputs):
        with open(self.path("e0s", "shift.json"), "w") as fh:
            json.dump({"sha256": {p: sha256(p) for p in inputs}}, fh)

    def run_main(self, *args, **kw):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(out):
            rc = mj.main(list(args) + ["--time", "1:00:00", "--out", self.path("job"),
                                       "--split", self.path("split"), "--e0s", self.path("e0s"),
                                       "--foundation", self.path("found", "m.model")],
                         machine=kw.get("machine", MACHINE))
        return rc, out.getvalue()

    def read(self, name):
        with open(self.path("job", name)) as fh:
            return fh.read()

    def refused(self, *args, **kw):
        rc, out = self.run_main(*args, **kw)
        self.assertEqual(rc, 1, out)
        self.assertFalse(os.path.exists(self.path("job")))

    def test_timing_is_the_seed_job_with_one_epoch(self):
        self.assertEqual(self.run_main("train", "--seed", "1")[0], 0)
        seed = self.read("config.yaml").splitlines()
        os.rename(self.path("job"), self.path("seed-1"))
        self.assertEqual(self.run_main("train", "--seed", "1", "--epochs", "1")[0], 0)
        timing = self.read("config.yaml").splitlines()
        self.assertEqual([p for p in zip(seed, timing) if p[0] != p[1]],
                         [("max_num_epochs: 130", "max_num_epochs: 1"),
                          ('name: "zn-v1-seed1"', 'name: "zn-v1-timing"')])
        self.assertEqual(len(seed), len(timing))
        self.assertIn('train_file: "%s"' % self.path("split", "train.xyz"), seed)
        self.assertIn('E0s: "%s"' % self.path("e0s", "E0s.json"), seed)
        self.assertFalse([l for l in seed if l.startswith("test_")])

    def test_scripts_are_valid_bash(self):
        for args in (("eval",), ("train", "--seed", "2")):
            self.assertEqual(self.run_main(*args)[0], 0)
            subprocess.check_call(["bash", "-n", self.path("job", "submit.sh")])
            self.assertIn("cd %s\n" % self.path("job"), self.read("submit.sh"))
            self.assertIn("commit c0ffee", self.read("submit.sh"))
            os.rename(self.path("job"), self.path(args[0]))

    def test_eval_needs_no_e0s_and_runs_valid_first(self):
        os.remove(self.path("e0s", "shift.json"))
        self.assertEqual(self.run_main("eval")[0], 0)
        s = self.read("submit.sh")
        self.assertLess(s.index("pred_valid.xyz"), s.index("pred_train.xyz"))

    def test_refuses_missing_e0s_or_e0s_of_other_files(self):
        os.remove(self.path("e0s", "shift.json"))
        self.refused("train", "--seed", "1")
        self.shift([self.path("split", "train.xyz"), self.path("split", "valid.xyz")])
        self.refused("train", "--seed", "1")

    def test_refuses_changed_data_dirty_tree_or_other_machine(self):
        self.refused("eval", machine=dict(MACHINE, name="neumann"))
        self.dirty = True
        self.refused("eval")
        self.dirty = False
        with open(self.path("split", "valid.xyz"), "a") as fh:
            fh.write("x")
        self.refused("eval")


if __name__ == "__main__":
    unittest.main()
