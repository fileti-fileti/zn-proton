"""export_labels.py: extxyz export of a synthetic label set (stdlib only).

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
import check_labels as cl  # noqa: E402
import export_labels as ex  # noqa: E402
import label_map as lm  # noqa: E402
from select_frames import sha256  # noqa: E402
from test_check_labels import SYM, coords, edit  # noqa: E402
from test_label_map import GOOD, make_set  # noqa: E402

INP = ("&FORCE_EVAL\n  &SUBSYS\n    &CELL\n      ABC 10.5 10.5 10.5\n    &END CELL\n"
       "  &END SUBSYS\n&END FORCE_EVAL\n")


def make_export_set(root, channel="E1", test=(3, 8), jobs=GOOD, ntraj=10, legacy=None):
    """make_set + REFTRAJ.inp with a cell, .out energies = .ener, manifest, selection, map.
    legacy=(T, run): a manifest as select_legacy_extra.py writes it."""
    make_set(root, ntraj, jobs)
    for job in jobs:
        d = os.path.join(root, "jobs", job[0])
        ener = cl.read_ener(os.path.join(d, "REFTRAJ-1.ener"))
        with open(os.path.join(d, "REFTRAJ.out")) as fh:
            tail = fh.read().splitlines()[-1]
        with open(os.path.join(d, "REFTRAJ.out"), "w") as fh:
            fh.writelines(" ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:   %.15f\n" % e
                          for _, e, _ in ener)
            fh.write(tail + "\n")
        with open(os.path.join(d, "REFTRAJ.inp"), "w") as fh:
            fh.write(INP)
    with open(os.path.join(root, "manifest.tsv"), "w") as fh:
        fh.write("index\ttemp_K\trun\tsplit\tsnapshot\ttime_fs\tsource\tcomment\n" if legacy else
                 "index\tchannel\tdelta0\tsplit\tstep\ttime_fs\twindow\tsource\tcomment\n")
        for k in range(1, ntraj + 1):
            split = "test" if k in test else "train"
            if legacy:
                fh.write("%d\t%s\t%s\t%s\t%d\t%.1f\t/x/PRODUCTION-pos-1.xyz\ti = %d\n"
                         % ((k,) + legacy + (split, 2950 + 50 * k, 1975.0 + 25 * k, k)))
                continue
            fh.write("%d\t%s\t-0.70\t%s\t%d\t%.1f\t/x/v3/%s/w-0.70\t/x/UMB-pos-1.xyz\ti = %d\n"
                     % (k, channel, split, 500 + 50 * k, 250.0 + 25 * k, channel, k))
    with open(os.path.join(root, "selection.json"), "w") as fh:
        json.dump({"files": {f: sha256(os.path.join(root, f))
                             for f in ("frames.xyz", "manifest.tsv")}}, fh)
    rows, _, errors, (traj, tsha, n) = lm.build_map(root)
    assert not errors, errors
    lm.write_tsv(os.path.join(root, "label_map.tsv"), rows,
                 ["commit abc", "source %s sha256 %s frames %d" % (traj, tsha, n)])
    return root


def read_extxyz(path):
    """-> [(comment, [line fields])]."""
    frames = []
    with open(path) as fh:
        while True:
            head = fh.readline()
            if not head.strip():
                break
            comment = fh.readline().rstrip("\n")
            frames.append((comment, [fh.readline().split() for _ in range(int(head))]))
    return frames


def field(comment, key):
    return next(t.split("=", 1)[1] for t in comment.split() if t.startswith(key + "="))


class Export(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "set-a")
        os.makedirs(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def export(self, setdirs=None):
        records, cell, inputs, errors = ex.collect(setdirs or [self.root])
        self.assertEqual(errors, [])
        out = os.path.join(self.tmp.name, "out")
        files = ex.write_export(out, records, cell, "energy", "forces")
        return out, files

    def errors(self):
        return ex.collect([self.root])[3]

    def test_train_and_test_files(self):
        make_export_set(self.root)
        out, files = self.export()
        self.assertEqual(sorted(files), ["manifest.tsv", "test.xyz", "train.xyz"])
        train = read_extxyz(os.path.join(out, "train.xyz"))
        test = read_extxyz(os.path.join(out, "test.xyz"))
        self.assertEqual([int(field(c, "frame")) for c, _ in train], [1, 2, 4, 5, 6, 7, 9, 10])
        self.assertEqual([int(field(c, "frame")) for c, _ in test], [3, 8])
        c, atoms = test[0]                      # frame 3: job f01-06 (id 100), row 3, -3 Ha
        self.assertIn('Lattice="10.5 0.0 0.0 0.0 10.5 0.0 0.0 0.0 10.5"', c)
        self.assertIn("Properties=species:S:1:pos:R:3:forces:R:3 ", c)
        self.assertIn('pbc="T T T"', c)
        self.assertEqual(field(c, "energy"), "%.10f" % (-3.0 * 27.211386))
        for k, v in (("config_type", "umbrella_E1"), ("label_set", "set-a"), ("split", "test"),
                     ("channel", "E1"), ("delta0", "-0.70"), ("step", "650"),
                     ("window", "/x/v3/E1/w-0.70"), ("job_id", "100")):
            self.assertEqual(field(c, k), v)
        self.assertEqual([a[0] for a in atoms], list(SYM))
        for got, want in zip(atoms[1][1:], list(coords(3)[1][1:]) + [0.01 * 51.422067, 0, 0]):
            self.assertAlmostEqual(float(got), want, places=10)
        c4 = train[2][0]                        # frame 4: rerun f04-06 (id 101), row 1, -1 Ha
        self.assertEqual((field(c4, "job_id"), field(c4, "energy")),
                         ("101", "%.10f" % -27.211386))

    def test_manifest(self):
        make_export_set(self.root)
        out, files = self.export()
        with open(os.path.join(out, "manifest.tsv")) as fh:
            lines = fh.read().splitlines()
        self.assertEqual(lines[0].split("\t"), list(ex.MANIFEST))
        self.assertEqual(len(lines), 11)
        self.assertEqual(lines[3].split("\t")[:4], ["train.xyz", "3", "set-a", "4"])
        self.assertEqual(lines[9].split("\t")[:4], ["test.xyz", "1", "set-a", "3"])
        self.assertEqual(lines[9].split("\t")[4:], [
            "E1", "-0.70", "-", "-", "test", "650", "/x/v3/E1/w-0.70", "-", "-",
            "jobs/f01-06", "100", "3", "%.15f" % -3.0])
        self.assertEqual(files["train.xyz"], sha256(os.path.join(out, "train.xyz")))

    def test_two_sets_in_order(self):
        make_export_set(self.root)
        b = os.path.join(self.tmp.name, "set-b")
        os.makedirs(b)
        make_export_set(b, channel="E3", test=())
        out, files = self.export([self.root, b])
        train = read_extxyz(os.path.join(out, "train.xyz"))
        self.assertEqual(len(train), 18)
        self.assertEqual([field(c, "label_set") for c, _ in train], ["set-a"] * 8 + ["set-b"] * 10)
        self.assertEqual(field(train[8][0], "config_type"), "umbrella_E3")
        self.assertEqual(len(read_extxyz(os.path.join(out, "test.xyz"))), 2)

    def test_legacy_extra_set(self):
        make_export_set(self.root)
        b = os.path.join(self.tmp.name, "set-b")
        os.makedirs(b)
        make_export_set(b, test=(), legacy=("300", "set-1"))
        out, _ = self.export([self.root, b])
        train = read_extxyz(os.path.join(out, "train.xyz"))
        self.assertEqual(field(train[7][0], "config_type"), "umbrella_E1")
        self.assertIn(" config_type=legacy_300K label_set=set-b frame=1 temp_K=300 run=set-1 "
                      "split=train snapshot=3000 time_fs=2000.0 job_id=100", train[8][0])
        self.assertNotIn("window=", train[8][0])
        with open(os.path.join(out, "manifest.tsv")) as fh:
            row = dict(zip(ex.MANIFEST, fh.read().splitlines()[9].split("\t")))
        self.assertEqual([row[c] for c in ex.ORIGIN],
                         ["-", "-", "300", "set-1", "train", "-", "-", "3000", "2000.0"])
        self.assertEqual((row["job_id"], row["energy_Ha"]), ("100", "%.15f" % -1.0))

    def test_unknown_manifest_columns_fail(self):
        make_export_set(self.root)
        edit(os.path.join(self.root, "manifest.tsv"), "delta0", "delta")
        sel = os.path.join(self.root, "selection.json")
        with open(sel) as fh:
            info = json.load(fh)
        info["files"]["manifest.tsv"] = sha256(os.path.join(self.root, "manifest.tsv"))
        with open(sel, "w") as fh:
            json.dump(info, fh)
        self.assertIn("columns of 0 known kinds", self.errors()[0])

    def test_map_file_that_differs_fails(self):
        make_export_set(self.root)
        edit(os.path.join(self.root, "label_map.tsv"), "4\tjobs/f04-06\t101\t1\t4",
             "4\tjobs/f04-06\t101\t2\t4")
        self.assertIn("label_map.tsv differs from the map rebuilt now, from its data row 4",
                      self.errors()[0])

    def test_map_of_another_source_fails(self):
        make_export_set(self.root)
        p = os.path.join(self.root, "label_map.tsv")
        with open(p) as fh:
            text = fh.read()
        sha = sha256(os.path.join(self.root, "frames.xyz"))
        with open(p, "w") as fh:
            fh.write(text.replace(sha, "0" * 64))
        self.assertIn("label_map.tsv source is not the current frames.xyz", self.errors()[0])

    def test_manifest_changed_after_selection_fails(self):
        make_export_set(self.root)
        edit(os.path.join(self.root, "manifest.tsv"), "\ttrain\t", "\ttest\t")
        self.assertIn("manifest.tsv: sha256 differs from selection.json", self.errors()[0])

    def test_energy_out_vs_ener_fails(self):
        make_export_set(self.root)
        edit(os.path.join(self.root, "jobs", "f07-10", "REFTRAJ.out"),
             "-1.000000000000000", "-1.000000100000000")
        self.assertIn("frame 7 (jobs/f07-10 row 1): REFTRAJ.out energy", self.errors()[0])

    def test_cells_that_differ_fail(self):
        make_export_set(self.root)
        edit(os.path.join(self.root, "jobs", "f07-10", "REFTRAJ.inp"), "ABC 10.5", "ABC 10.6")
        self.assertIn("cells differ: 10.5 10.5 10.5 in set-a/jobs/f01-06, set-a/jobs/f04-06; "
                      "10.6 10.5 10.5 in set-a/jobs/f07-10", self.errors()[0])

    def test_cell_vectors_not_handled(self):
        make_export_set(self.root)
        edit(os.path.join(self.root, "jobs", "f01-06", "REFTRAJ.inp"),
             "      ABC 10.5 10.5 10.5\n", "      A 10.5 0 0\n")
        self.assertIn("&CELL line not handled: A 10.5 0 0", self.errors()[0])

    def test_main_reports_and_refuses(self):
        make_export_set(self.root)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ex.main([self.root]), 0)
        self.assertIn("set-a train: umbrella_E1 8", out.getvalue())
        self.assertIn("set-a test: umbrella_E1 2", out.getvalue())
        self.assertIn("frames 10, atoms per frame 3, cell 10.5 10.5 10.5 A", out.getvalue())
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(ex.main([self.root, "--out", self.root]), 1)
            self.assertEqual(ex.main([self.root, "--energy-key", "forces"]), 1)
            self.assertEqual(ex.main([self.root, "--energy-key", "pbc"]), 1)
        self.assertIn("refusing: %s exists" % self.root, err.getvalue())


if __name__ == "__main__":
    unittest.main()
