"""build_dataset.py and make_atom_refs.py on synthetic data (stdlib only).

Run: python3 -I -m unittest discover -s src/dataset/tests
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import build_dataset as bd  # noqa: E402
import export_labels as ex  # noqa: E402
import make_atom_refs as ar  # noqa: E402
from test_check_labels import edit  # noqa: E402
from test_export_labels import make_export_set  # noqa: E402

SYM = ("O", "H", "H")
N = 6


def geom(num, snap):
    return [(el, 10 * num + 0.1 * snap + i, 0.5 * i, 0.25) for i, el in enumerate(SYM)]


def make_run(root, temp, num, repeat=None):
    """N labels at snapshots 3, 5, ...; repeat=(a, b): label b relives label a's geometry."""
    d = os.path.join(root, str(temp), "set-%d" % num)
    os.makedirs(d)
    g = {s: geom(num, s) for s in range(1, 2 * N + 3)}
    if repeat:
        a, b = (3 + 2 * (k - 1) for k in repeat)
        g[b] = [(el, x + 1e-7, y, z) for el, x, y, z in g[a]]

    def xyz(atoms, comment):
        return "3\n %s\n" % comment + "".join("%s %.10f %.10f %.10f\n" % a for a in atoms)

    with open(os.path.join(d, "PRODUCTION-pos-1.xyz"), "w") as fh:
        fh.writelines(xyz(g[s], "i = %d, time = %.3f, E = -9.0" % (s, 0.5 * s))
                      for s in sorted(g))
    snaps = [3 + 2 * k for k in range(N)]
    e = [-10.0 - 0.001 * num - 0.01 * k for k in range(N)]
    with open(os.path.join(d, "REFTRAJ-pos-1.xyz"), "w") as fh:
        fh.writelines(xyz(g[s], "i = %d, time = 0.000, E = %.10f" % (s, x))
                      for s, x in zip(snaps, e))
    with open(os.path.join(d, "REFTRAJ-1.ener"), "w") as fh:
        fh.write("# header\n")
        fh.writelines("%d 0.0 0.0 0.0 %.9f 0.0 1.0\n" % (s, x) for s, x in zip(snaps, e))
    with open(os.path.join(d, "REFTRAJ.out"), "w") as fh:
        fh.writelines(" ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:  %.15f\n" % x for x in e)
    with open(os.path.join(d, "REFTRAJ-frc-1.xyz"), "w") as fh:
        for k in range(N):
            fh.write(" ATOMIC FORCES in [a.u.]\n\n # Atom   Kind   Element   X  Y  Z\n")
            fh.writelines("%d 1 %s %.8f 0.0 0.0\n" % (i + 1, el, 0.01 * (k + 1))
                          for i, el in enumerate(SYM))
            fh.write(" SUM OF ATOMIC FORCES 0 0 0 0\n")
    with open(os.path.join(d, "REFTRAJ.inp"), "w") as fh:
        fh.write("&CELL\n ABC 10.5 10.5 10.5\n&END CELL\n FIRST_SNAPSHOT 3\n STRIDE 2\n")
    return d


class Dataset(unittest.TestCase):
    ASKED = {"train": (6, 4, 3), "test": (2, 2, 2)}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "legacy")
        for t, n, _ in bd.RUNS:
            make_run(self.root, t, n, (2, 4) if n == 9 else None)
        lset = os.path.join(self.tmp.name, "u1")
        os.makedirs(lset)
        make_export_set(lset)
        self.exp = os.path.join(self.tmp.name, "exp")
        self.saved = (ex.git_state, bd.git_state)
        ex.git_state = bd.git_state = lambda: ("c0ffee", False)
        self.addCleanup(self.restore)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ex.main([lset, "--out", self.exp]), 0)

    def restore(self):
        ex.git_state, bd.git_state = self.saved

    def build(self):
        return bd.build(self.root, self.exp, self.ASKED, procs=1)

    def test_counts_splits_and_values(self):
        data, info = self.build()
        self.assertEqual(info["counts"]["train"], {"legacy_300K": 6, "legacy_400K": 4,
                                                   "legacy_500K": 3, "umbrella_E1": 8})
        self.assertEqual(info["counts"]["test"], {"legacy_300K": 2, "legacy_400K": 2,
                                                  "legacy_500K": 2, "umbrella_E1": 2})
        test_runs = {r[2][1] for r in data["test"] if r[2][0].startswith("legacy")}
        self.assertEqual(test_runs, {"set-5", "set-8", "set-10"})
        comment, body, row = data["train"][0]
        self.assertIn("run=set-1 snapshot=3 time_fs=1.5", comment)
        self.assertAlmostEqual(float(bd.field(comment, "energy")), -10.001 * 27.211386, 9)
        self.assertAlmostEqual(float(body.split()[4]), 0.01 * 51.422067, 9)

    def test_extra_legacy_frames_in_the_export(self):
        lset = os.path.join(self.tmp.name, "x1")
        os.makedirs(lset)
        make_export_set(lset, legacy=("500", "set-9"))
        self.exp = os.path.join(self.tmp.name, "exp-x")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ex.main([lset, "--out", self.exp]), 0)
        data, info = self.build()
        self.assertEqual(info["counts"]["train"], {"legacy_300K": 6, "legacy_400K": 4,
                                                   "legacy_500K": 3 + 8})
        self.assertEqual(data["train"][-8][2][:4], ("legacy_500K", "x1/set-9", "1", "2000.0"))

    def test_relived_frame_is_dropped(self):
        _, info = self.build()
        distinct = {r["dir"].split("set-")[1]: r["distinct"] for r in info["runs"]}
        self.assertEqual(distinct.pop("9"), N - 1)
        self.assertEqual(set(distinct.values()), {N})

    def test_failures(self):
        cases = {
            "position": ("REFTRAJ-pos-1.xyz", "O 10.3000000000", "O 10.3001000000"),
            "energy": ("REFTRAJ-1.ener", "-10.001000000", "-10.002000000"),
            "scf": ("REFTRAJ.out", " ENERGY| Total", " SCF run NOT converged\n ENERGY| Total"),
            "cell": ("REFTRAJ.inp", "10.5 10.5 10.5", "18.0364 18.0364 18.0364"),
            "element": ("REFTRAJ-frc-1.xyz", "1 1 O 0.01000000", "1 1 N 0.01000000"),
        }
        for why, (f, old, new) in sorted(cases.items()):
            path = os.path.join(self.root, "300", "set-1", f)
            with open(path) as fh:
                text = fh.read()
            self.assertIn(old, text, why)
            with open(path, "w") as fh:
                fh.write(text.replace(old, new, 1))
            with self.assertRaises(ValueError, msg=why):
                self.build()
            with open(path, "w") as fh:
                fh.write(text)
        self.build()

    def test_changed_export_fails(self):
        edit(os.path.join(self.exp, "train.xyz"), "config_type", "config_typo")
        with self.assertRaises(ValueError):
            self.build()

    def test_output(self):
        out = os.path.join(self.tmp.name, "v1")
        args = ["--root", self.root, "--export", self.exp, "--out", out, "--train", "6", "4",
                "3", "--test", "2", "2", "2"]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(bd.main(args), 0)
        with open(os.path.join(self.exp, "train.xyz")) as fh:
            umbrella = fh.read()
        with open(os.path.join(out, "train.xyz")) as fh:
            self.assertTrue(fh.read().endswith(umbrella))
        with open(os.path.join(out, "sha256sums.txt")) as fh:
            for line in fh:
                sha, f = line.split()
                self.assertEqual(sha, bd.sha256(os.path.join(out, f)))
        with open(os.path.join(out, "manifest.tsv")) as fh:
            self.assertEqual(len(fh.readlines()), 1 + 21 + 8)

    def test_pick(self):
        self.assertEqual(bd.pick(list(range(10)), 4), [0, 3, 6, 9])
        self.assertEqual(bd.share(10, 4), [3, 3, 2, 2])


class Atoms(unittest.TestCase):
    def test_inputs(self):
        for el, (q, mult) in ar.ATOMS.items():
            self.assertEqual((q + mult) % 2, 1, el)  # parity: electrons and 2S+1
            t = ar.input_text(el)
            self.assertIn("MULTIPLICITY %d\n" % mult, t)
            self.assertIn("POTENTIAL GTH-PBE-q%d\n" % q, t)
            self.assertEqual(len(re.findall(r"^\s*UKS$", t, re.M)), 1)

    def test_job_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "a")
            ar.make(out, "c0ffee", "n09", "02:00:00")
            with open(os.path.join(out, "submit.sh")) as fh:
                s = fh.read()
            self.assertIn("--nodelist=n09", s)
            for el in ar.ATOMS:
                self.assertIn("atom_%s.inp" % el, s)
            with open(os.path.join(out, "job.json")) as fh:
                self.assertEqual(json.load(fh)["atoms"]["O"]["multiplicity"], 3)


if __name__ == "__main__":
    unittest.main()
