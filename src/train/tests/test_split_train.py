"""split_train.py on synthetic frames (stdlib only).

Run: python3 -I -m unittest discover -s src/train/tests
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
import split_train as st  # noqa: E402


def frame(config, key, value, split="train"):
    return ('1\nLattice="9 0 0 0 9 0 0 0 9" Properties=species:S:1:pos:R:3:forces:R:3 energy=-1.0 '
            'config_type=%s split=%s %s=%s\nH 0.0 0.0 %s 0.0 0.0 0.0\n'
            % (config, split, key, value, value))


def legacy(t, **kw):
    return frame("legacy_300K", "time_fs", "%.1f" % t, **kw)


def umbrella(step, **kw):
    return frame("umbrella_E1", "step", str(step), **kw)


def dataset(d, text):
    os.makedirs(d)
    path = os.path.join(d, "train.xyz")
    with open(path, "w") as fh:
        fh.write(text)
    with open(os.path.join(d, "sha256sums.txt"), "w") as fh:
        fh.write("%s  train.xyz\n" % st.sha256(path))
    return d


class Split(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, saved = tmp.name, st.git_state
        st.git_state = lambda: ("c0ffee", False)
        self.addCleanup(setattr, st, "git_state", saved)

    def run_main(self, args, expect):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = st.main(args, expect)
        return rc, out.getvalue()

    def test_cuts_and_unchanged_frames(self):
        train = [legacy(1000), legacy(2750), umbrella(550), umbrella(1300)]
        drop = [legacy(2775), umbrella(1350)]
        valid = [legacy(2800), legacy(3000), umbrella(1400), umbrella(1500)]
        d = dataset(os.path.join(self.tmp, "v"), "".join(
            valid[:1] + train[:2] + drop + valid[1:] + train[2:]))
        out = os.path.join(self.tmp, "out")
        rc, _ = self.run_main([d, "--out", out], {"train": 4, "valid": 4, "dropped": 2})
        self.assertEqual(rc, 0)
        for name, want in (("train.xyz", train), ("valid.xyz", valid)):
            with open(os.path.join(out, name)) as fh:
                self.assertEqual(fh.read(), "".join(want))
            st.check_sum(out, name)
        with open(os.path.join(out, "split.json")) as fh:
            self.assertEqual(json.load(fh)["counts"]["dropped"],
                             {"legacy_300K": 1, "umbrella_E1": 1})

    def test_protocol_counts(self):
        """The protocol's frames give its counts: 3737, 52, 198 (legacy 63, umbrella 135)."""
        text = "".join([legacy(1000 + i % 1000) for i in range(2800)]
                       + [legacy(2000 + 25 * i) for i in range(41)] * 7
                       + [umbrella(550 + 50 * i) for i in range(20)] * 45)
        rc, out = self.run_main([dataset(os.path.join(self.tmp, "v"), text)], None)
        self.assertEqual(rc, 0, out)
        self.assertIn("legacy_300K 63, umbrella_E1 135", out)

    def test_failures(self):
        ok = {"train": 1, "valid": 1, "dropped": 0}
        good = legacy(1000) + legacy(2900)
        cases = {"test frame": legacy(1000, split="test") + legacy(2900),
                 "unknown kind": frame("other", "time_fs", "1.0") + legacy(2900),
                 "counts": good + legacy(1001)}
        self.assertEqual(self.run_main([dataset(os.path.join(self.tmp, "g"), good)], ok)[0], 0)
        for why, text in cases.items():
            d = dataset(os.path.join(self.tmp, why), text)
            self.assertEqual(self.run_main([d, "--out", d + "-out"], ok)[0], 1, why)
            self.assertFalse(os.path.exists(d + "-out"), why)
        with open(os.path.join(self.tmp, "g", "train.xyz"), "a") as fh:
            fh.write(legacy(1001))
        rc, out = self.run_main([os.path.join(self.tmp, "g")], ok)
        self.assertEqual(rc, 1)
        self.assertIn("sha256sums", out)


if __name__ == "__main__":
    unittest.main()
