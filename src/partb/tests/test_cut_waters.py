"""cut_waters.py on a synthetic cluster dir (stdlib only).

Run: python3 -I -m unittest discover -s src/partb/tests
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cut_waters as cw  # noqa: E402
import make_cluster_job as mk  # noqa: E402

# Zn, Cl, a donor water (frame atoms 10-12), a urea O stand-in, a second water (20-22)
ATOMS = [("Zn", 0.0, 0.0, 0.0), ("Cl", 2.25, 0.0, 0.0),
         ("O", -2.0, 0.0, 0.0), ("H", -2.5, 0.8, 0.0), ("H", -2.5, -0.8, 0.0),
         ("O", 0.0, 2.0, 0.0),
         ("O", 0.0, -3.0, 0.0), ("H", 0.0, -3.96, 0.0), ("H", 0.9, -2.7, 0.0)]
TABLE = [(1, "Zn", 5, "Zn", "Zn_D"), (2, "Cl", 6, "Cl", "Zn_D shell"),
         (10, "O", 7, "water", "donor"), (11, "H", 7, "water", "donor"),
         (12, "H", 7, "water", "donor"), (15, "O", 8, "urea", "Zn_D shell"),
         (20, "O", 9, "water", "within 3.0 A of O_D"), (21, "H", 9, "water", "within 3.0 A of O_D"),
         (22, "H", 9, "water", "within 3.0 A of O_D")]


def write_clusters(d, atoms=ATOMS, table=TABLE):
    os.makedirs(d)
    with open(os.path.join(d, "clusters.json"), "w") as fh:
        json.dump({"h_max_A": 1.3}, fh)
    with open(os.path.join(d, "E9.xyz"), "w") as fh:
        for k, grid in enumerate(("-0.70", "+0.70")):
            fh.write("%d\nchannel=E9 grid=%s window=w%s step=%d delta=%s charge=1 "
                     "multiplicity=1 unwrapped=1\n" % (len(atoms), grid, grid, 1500 - k, grid))
            for el, x, y, z in atoms:
                fh.write("%s %.10f %.10f %.10f\n" % (el, x + 5.0 * k, y, z))   # frame 2: x + 5
    with open(os.path.join(d, "E9_atoms.tsv"), "w") as fh:
        fh.write("cluster_index\tatom\telement\tunit\tunit_type\treason\n")
        for k, (atom, el, unit, typ, why) in enumerate(table, 1):
            fh.write("%d\t%d\t%s\t%d\t%s\t%s\n" % (k, atom, el, unit, typ, why))


class CutWaters(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cl = os.path.join(self.tmp.name, "clusters")
        self.out = os.path.join(self.tmp.name, "waters")

    def tearDown(self):
        self.tmp.cleanup()

    def test_two_waters(self):
        write_clusters(self.cl)
        rec = cw.write(self.cl, "E9", "-0.70", self.out, "abc123", ["x"])
        self.assertEqual([m["channel"] for m in rec["waters"]], ["E9w7", "E9w9"])
        self.assertEqual(rec["waters"][0]["frame_atoms"], [10, 11, 12])
        self.assertEqual(rec["waters"][0]["role"], "donor")
        self.assertEqual(rec["waters"][1]["OH_A"], [0.96, 0.9487])
        self.assertEqual(sorted(rec["source_sha256"]), ["E9.xyz", "E9_atoms.tsv", "clusters.json"])
        with open(os.path.join(self.out, "waters.json")) as fh:
            self.assertEqual(json.load(fh)["sha256"], rec["sha256"])
        frames = mk.read_frames(os.path.join(self.out, "E9w9.xyz"))
        self.assertEqual(len(frames), 1)
        kv, atoms = frames[0]
        self.assertEqual((kv["channel"], kv["grid"], kv["charge"], kv["multiplicity"]),
                         ("E9w9", "-0.70", "0", "1"))
        self.assertEqual((kv["window"], kv["step"], kv["source"], kv["unit"]),
                         ("w-0.70", "1500", "E9", "9"))
        self.assertEqual(atoms, [("O", 0.0, -3.0, 0.0), ("H", 0.0, -3.96, 0.0),
                                 ("H", 0.9, -2.7, 0.0)])
        # the second frame is cut as well
        rec2 = cw.write(self.cl, "E9", "+0.70", os.path.join(self.tmp.name, "w2"), "abc", ["x"])
        _, atoms2 = mk.read_frames(os.path.join(self.tmp.name, "w2", "E9w7.xyz"))[0]
        self.assertEqual(atoms2[0], ("O", 3.0, 0.0, 0.0))
        self.assertEqual(rec2["grid"], 0.7)
        # make_cluster_job reads the output: neutral singlet, one cell for the water
        job = mk.make(self.out, [("E9w7", "-0.70", "pbe-d3_tzv2p", 800, 60),
                                 ("E9w7", "-0.70", "pbe0-d3_tzv2p_admm", 800, 60,
                                  {"pairlist": "full"})],
                      6.0, os.path.join(self.tmp.name, "job"), "pB-x", "abc123", "2:00:00",
                      "n12s")
        self.assertEqual([(c["charge"], c["multiplicity"], c["natoms"]) for c in job["calcs"]],
                         [(0, 1, 3), (0, 1, 3)])
        self.assertEqual(job["calcs"][1]["input"], "E9w7_d-0.70_pbe0-d3_tzv2p_admm_c800-60_pl.inp")

    def test_refusals(self):
        stretched = list(ATOMS)
        stretched[7] = ("H", 0.0, -4.4, 0.0)            # O-H 1.40 A
        bad_el = list(TABLE)
        bad_el[3] = (11, "C", 7, "water", "donor")
        short = list(TABLE)
        short[4] = (12, "H", 8, "urea", "x")             # water unit 7 left as O + H
        no_water = [r[:3] + ("urea", "x") for r in TABLE]
        cases = [(stretched, TABLE, "-0.70"), (ATOMS, bad_el, "-0.70"), (ATOMS, short, "-0.70"),
                 (ATOMS, no_water, "-0.70"), (ATOMS, TABLE, "+0.30"), (ATOMS, TABLE[:-1], "-0.70")]
        for k, (atoms, table, grid) in enumerate(cases):
            cl = os.path.join(self.tmp.name, "c%d" % k)
            write_clusters(cl, atoms, table)
            with self.assertRaises(ValueError, msg=k):
                cw.write(cl, "E9", grid, self.out, "abc", ["x"])
            self.assertFalse(os.path.exists(self.out), msg=k)


if __name__ == "__main__":
    unittest.main()
