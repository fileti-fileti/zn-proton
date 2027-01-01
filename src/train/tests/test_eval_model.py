"""eval_model.py on labels with known errors (stdlib only).

Run: python3 -I -m unittest discover -s src/train/tests
"""
import contextlib
import io
import json
import math
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import eval_model as em  # noqa: E402

L = 12.0
SHIFT = (0.02, -0.01, 0.03, 0.0, 0.01)  # eV/A, block offsets of the bias; mean 0.01


def write(path, frames, pred):
    keys = ("MACE_energy", "MACE_forces") if pred else ("energy", "forces")
    with open(path, "w") as fh:
        for info, el, x, e, f in frames:
            fh.write('%d\nLattice="%s 0 0 0 %s 0 0 0 %s" Properties=species:S:1:pos:R:3:%s:R:3 '
                     '%s=%.10f %s pbc="T T T"\n' % (len(el), L, L, L, keys[1], keys[0], e, info))
            fh.writelines("%s %.8f %.8f %.8f %.10f %.10f %.10f\n" % ((s,) + tuple(p) + tuple(q))
                          for s, p, q in zip(el, x, f))


def dataset(bias, legacy_error=0.0, legacy_frames=723, perpendicular=0.0):
    """-> (labels, predictions). In each window the H force error is (bias + SHIFT[block]) g,
    so the error of F_d is that factor, plus a part normal to g; the energy error at +0.40 is
    0.1 eV above that at -0.40. Legacy: error legacy_error on every force component of Cl."""
    rnd = random.Random(2)
    lab, pred = [], []
    for k in range(legacy_frames):
        t = (300, 400, 500)[k % 3]
        el, x = ["Cl", "H"], [[rnd.uniform(0, L) for _ in range(3)] for _ in range(2)]
        f = [[rnd.uniform(-1, 1) for _ in range(3)] for _ in el]
        info, e = "config_type=legacy_%dK" % t, -100.0 + 0.5 * (-1) ** (k // 3)
        lab.append((info, el, x, e, f))
        pred.append((info, el, x, e + 0.02, [[v + legacy_error for v in f[0]], f[1]]))
    for ch, ((d, h, a), want) in em.PAIRS.items():
        el = ["C"] * 462
        for i, s in zip((d, h, a), want):
            el[i] = s
        for d0 in em.DELTA0:
            order = list(range(20))
            rnd.shuffle(order)  # the blocks must follow the step, not the file
            for i in order:
                x = [[1.0, 1.0, 1.0] for _ in el]
                # H next to the cell edge: D and A are across the boundary
                x[h] = [L - 0.1, 6.0, 6.0]
                x[d], x[a] = [0.9, 6.0, 6.0], [L - 1.3, 6.9, 6.0]
                u = (-1.0, 0.0, 0.0)  # D -> H
                r = math.hypot(1.2, 0.9)
                g = (u[0] - 1.2 / r, u[1] + 0.9 / r, 0.0)
                f = [[0.1, 0.2, 0.3] for _ in el]
                k = bias + SHIFT[i // 4]
                df = [k * g[0], k * g[1], perpendicular]
                info = ("config_type=umbrella_%s channel=%s delta0=%.2f step=%d"
                        % (ch, ch, d0, 550 + 50 * i))
                lab.append((info, el, x, -50.0, f))
                fp = list(f)
                fp[h] = [v + w for v, w in zip(f[h], df)]
                pred.append((info, el, x, -50.0 + (0.1 if d0 > 0 else 0.0), fp))
    return lab, pred


class Evaluate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, saved = tmp.name, em.git_state
        em.git_state = lambda: ("c0ffee", False)
        self.addCleanup(setattr, em, "git_state", saved)

    def path(self, name):
        return os.path.join(self.tmp, name)

    def evaluate(self, lab, *preds):
        write(self.path("test.xyz"), lab, False)
        args = []
        for k, p in enumerate(preds, start=1):
            write(self.path("s%d.xyz" % k), p, True)
            args.append("seed-%d=%s" % (k, self.path("s%d.xyz" % k)))
        out = self.path("out%d" % len(os.listdir(self.tmp)))
        with contextlib.redirect_stdout(io.StringIO()):
            rc = em.main(["--labels", self.path("test.xyz"), "--out", out, "--pred"] + args)
        if rc:
            self.assertFalse(os.path.exists(out))
            return rc, None
        with open(os.path.join(out, "report.json")) as fh:
            return rc, json.load(fh)

    def test_known_errors(self):
        rc, rep = self.evaluate(*dataset(0.005, legacy_error=0.03, perpendicular=0.5))
        self.assertEqual(rc, 0)
        r = rep["seeds"]["seed-1"]
        f = r["force_RMSE_meV_per_A"]
        self.assertAlmostEqual(f["legacy"]["Cl"], 30.0, 5)
        self.assertAlmostEqual(f["legacy"]["H"], 0.0, 5)
        self.assertAlmostEqual(f["legacy"]["all"], 30.0 / math.sqrt(2), 5)
        self.assertEqual(sorted(f), ["legacy", "legacy_300K", "legacy_400K", "legacy_500K",
                                     "umbrella_E1", "umbrella_E2", "umbrella_E3"])
        e = r["energy"]["legacy_300K"]
        self.assertEqual(e["frames"], 241)
        self.assertAlmostEqual(e["RMSE_meV_per_atom"], 10.0, 5)
        self.assertAlmostEqual(e["std_meV_per_atom"], 0.0, 5)
        self.assertAlmostEqual(e["labels_std_eV"], 0.5, 3)
        m = sum(SHIFT) / 5
        se = math.sqrt(sum((s - m) ** 2 for s in SHIFT) / 4 / 5)
        self.assertEqual(len(r["windows"]), 6)
        for w in r["windows"]:  # the boundary, the order and the normal part must not matter
            self.assertAlmostEqual(w["b_meV_per_A"], 1e3 * (0.005 + m), 4)
            self.assertAlmostEqual(w["SE_meV_per_A"], 1e3 * se, 4)
        for v in r["energy_error_difference_kcal_per_mol"].values():
            self.assertAlmostEqual(v, 2.3060548, 6)
        self.assertEqual(rep["verdict"], {"seed": "seed-1", "word": "adequate"})

    def test_verdict_is_of_the_first_seed(self):
        good, bad = dataset(0.0), dataset(-0.2)
        rc, rep = self.evaluate(good[0], good[1], bad[1])
        self.assertEqual(rep["verdict"]["word"], "adequate")
        self.assertAlmostEqual(rep["seeds"]["seed-2"]["windows"][0]["b_meV_per_A"], -190.0, 4)
        rc, rep = self.evaluate(good[0], bad[1], good[1])
        self.assertEqual(rep["verdict"]["word"], "not adequate")

    def test_verdict_rule(self):
        six = [(0.0, 1.0)] * 5
        for rmse, last, want in ((31.0, (41.0, 1.0), "adequate"), (31.1, (0, 1), "not adequate"),
                                 (20.0, (-41.1, 1.0), "inconclusive"),
                                 (20.0, (45.0, 1.0), "inconclusive"),
                                 (20.0, (-45.1, 1.0), "not adequate")):
            self.assertEqual(em.verdict(rmse, six + [last]), want, (rmse, last))

    def test_rehearsal_has_no_verdict(self):
        lab, pred = dataset(0.0, legacy_frames=6)
        rc, rep = self.evaluate(lab, pred)
        self.assertEqual(rc, 0)
        self.assertTrue(rep["verdict"]["word"].startswith("none"))
        rc, rep = self.evaluate(lab[:-1], pred[:-1])  # one window of 19
        self.assertIn(None, [w["SE_meV_per_A"] for w in rep["seeds"]["seed-1"]["windows"]])

    def test_failures(self):
        lab, pred = dataset(0.0, legacy_frames=6)
        swapped = [pred[1], pred[0]] + pred[2:]
        wrong = [(i, ["O" if s == "Cl" and len(el) > 9 else s for s in el], x, e, f)
                 for i, el, x, e, f in pred]
        wrong_lab = [(i, ["O" if s == "Cl" and len(el) > 9 else s for s in el], x, e, f)
                     for i, el, x, e, f in lab]
        for why, l, p in (("order", lab, swapped), ("missing frame", lab, pred[:-1]),
                          ("extra frame", lab[:-1], pred), ("acceptor", wrong_lab, wrong)):
            self.assertEqual(self.evaluate(l, p)[0], 1, why)


if __name__ == "__main__":
    unittest.main()
