"""shift_e0s.py on synthetic predictions (stdlib only; the model file is not read).

Run: python3 -I -m unittest discover -s src/train/tests
"""
import contextlib
import io
import json
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import shift_e0s as sh  # noqa: E402

EL = ["H", "H", "O", "C", "N", "Cl", "Zn", "H"]
ATOM_HA = {"H": -0.46, "C": -5.38, "N": -9.7, "O": -15.9, "Cl": -14.9, "Zn": -60.1}
FOUND = {"H": -1.1, "C": -1.2, "N": -3.1, "O": -1.5, "Cl": -0.3, "Zn": -0.01}


def xyz(path, frames, energy, forces):
    """frames: [(positions, energy, forces)]; keys as the labels or as eval_configs (ASE)."""
    with open(path, "w") as fh:
        for x, e, f in frames:
            if energy == "energy":
                head, row = "species:S:1:pos:R:3:forces:R:3", "%s %.10f %.10f %.10f"
            else:  # ASE: another column between pos and forces
                head, row = "species:S:1:pos:R:3:tag:I:1:MACE_forces:R:3", "%s %.8f %.8f %.8f 7"
            fh.write('%d\nLattice="9 0 0 0 9 0 0 0 9" Properties=%s %s=%.10f config_type=x\n'
                     % (len(EL), head, energy, e))
            for s, p, q in zip(EL, x, f):
                fh.write((row + " %.10f %.10f %.10f\n") % ((s,) + tuple(p) + tuple(q)))


class Shift(unittest.TestCase):
    C = -0.75  # eV/atom, the constant the script must find

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, saved = tmp.name, sh.git_state
        sh.git_state = lambda: ("c0ffee", False)
        self.addCleanup(setattr, sh, "git_state", saved)
        os.makedirs(self.path("split"))
        self.atoms = []
        for el, e in ATOM_HA.items():
            self.atoms.append(self.path("atom_%s.out" % el))
            with open(self.atoms[-1], "w") as fh:
                fh.write(" ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:  %.15f\n"
                         " PROGRAM ENDED AT\n" % e)
        rnd = random.Random(1)
        e0 = sum(ATOM_HA[s] * 27.211386 for s in EL)
        for name, noise in (("train", (0.02, -0.02, 0.0)), ("valid", (0.03, 0.01))):
            lab, pred = [], []
            for d in noise:  # eV/atom, zero mean on train
                x = [[rnd.uniform(0, 9) for _ in range(3)] for _ in EL]
                f = [[rnd.uniform(-1, 1) for _ in range(3)] for _ in EL]
                inter = rnd.uniform(-5, 5)
                lab.append((x, e0 + inter + len(EL) * (self.C + d), f))
                pred.append((x, sum(FOUND[s] for s in EL) + inter,
                             [[u + 0.1, v, w] for u, v, w in f]))
            xyz(self.path("split", name + ".xyz"), lab, "energy", f)
            xyz(self.path("pred-%s.xyz" % name), pred, "MACE_energy", f)
        with open(self.path("split", "sha256sums.txt"), "w") as fh:
            fh.writelines("%s  %s\n" % (sh.sha256(self.path("split", f)), f)
                          for f in ("train.xyz", "valid.xyz"))
        with open(self.path("model"), "w") as fh:
            fh.write("x")

    def path(self, *p):
        return os.path.join(self.tmp, *p)

    def run_main(self, **change):
        a = {"pred-train": self.path("pred-train.xyz"), "pred-valid": self.path("pred-valid.xyz"),
             "split": self.path("split"), "foundation": self.path("model"),
             "out": self.path("out")}
        a.update(change)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = sh.main([v for k in a for v in ("--" + k, a[k])] + ["--atoms"] + self.atoms,
                         read_e0s=lambda _: FOUND)
        return rc, out.getvalue()

    def test_constant_and_start(self):
        rc, out = self.run_main()
        self.assertEqual(rc, 0, out)
        with open(self.path("out", "E0s.json")) as fh:
            e0s = json.load(fh)
        for el, z in sh.Z.items():
            self.assertAlmostEqual(e0s[str(z)], ATOM_HA[el] * 27.211386 + self.C, 8)
        with open(self.path("out", "shift.json")) as fh:
            v = json.load(fh)["start"]["valid"]
        self.assertAlmostEqual(v["energy_RMSE_eV_per_atom"], ((0.03 ** 2 + 0.01 ** 2) / 2) ** 0.5, 8)
        self.assertAlmostEqual(v["force_RMSE_eV_per_A"], 0.1 / 3 ** 0.5, 8)
        self.assertIn("RMSE_E_per_atom=   22.36 meV, RMSE_F=   57.74 meV / A", out)

    def test_failures(self):
        rc, out = self.run_main(**{"pred-valid": self.path("pred-train.xyz")})
        self.assertEqual(rc, 1, "another file's frames")
        with open(self.atoms[0]) as fh:
            good = fh.read()
        for bad in ("SCF run NOT converged\n" + good, good.replace("PROGRAM", ""), good + good):
            with open(self.atoms[0], "w") as fh:
                fh.write(bad)
            self.assertEqual(self.run_main()[0], 1, bad[:30])
        with open(self.atoms[0], "w") as fh:
            fh.write(good)
        six, self.atoms = self.atoms, self.atoms[:5]
        self.assertEqual(self.run_main()[0], 1, "an element is missing")
        self.atoms = six
        self.assertFalse(os.path.exists(self.path("out")))
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(self.run_main()[0], 1, "out exists")


if __name__ == "__main__":
    unittest.main()
