"""make_cluster_job.py on a synthetic cluster file (stdlib only).

Run: python3 -I -m unittest discover -s src/partb/tests
"""
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import make_cluster_job as mk  # noqa: E402

ATOMS = [("Zn", 0.0, 0.0, 0.0), ("Cl", 2.25, 0.0, 0.0), ("O", -2.0, 0.0, 0.0),
         ("H", -2.5, 0.8, 0.0), ("H", -2.5, -0.8, 0.0)]


def write_clusters(d):
    os.makedirs(d)
    with open(os.path.join(d, "E9.xyz"), "w") as fh:
        for k, grid in enumerate(("-0.70", "+0.70")):
            fh.write("%d\nchannel=E9 grid=%s window=w%s step=%d delta=%s charge=1 "
                     "multiplicity=1 unwrapped=1\n" % (len(ATOMS), grid, grid, 1500 - k, grid))
            for el, x, y, z in ATOMS:
                fh.write("%s %.10f %.10f %.10f\n" % (el, x, y + 3.0 * k, z))   # frame 2: y + 3


class MakeClusterJob(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cl = os.path.join(self.tmp.name, "clusters")
        write_clusters(self.cl)
        self.out = os.path.join(self.tmp.name, "job")

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, calcs):
        return mk.make(self.cl, calcs, 6.0, self.out, "pB-test", "abc123", "1-00:00:00")

    def read(self, name):
        with open(os.path.join(self.out, name)) as fh:
            return fh.read()

    def test_inputs_and_submit(self):
        job = self.make([("E9", "-0.70", "pbe-d3_dzvp", 650, 65),
                         ("E9", "-0.70", "mp2_ccgrb-t", 800, 60)])
        a, b = [c["input"] for c in job["calcs"]]
        self.assertEqual(a, "E9_d-0.70_pbe-d3_dzvp_c650.inp")
        # largest per-frame extent: x -2.5..2.25 = 4.75 Å; 4.75 + 2 x 6 = 16.75 -> 17.0
        self.assertEqual(job["calcs"][0]["edge_A"], 17.0)
        pbe, mp2 = self.read(a), self.read(b)
        self.assertIn("ABC 17.0 17.0 17.0", pbe)
        self.assertIn("CHARGE 1", pbe)
        self.assertIn("CUTOFF 650\n      REL_CUTOFF 65", pbe)
        self.assertIn("&KIND Zn\n      BASIS_SET DZVP-MOLOPT-SR-GTH\n      POTENTIAL GTH-PBE-q12",
                      pbe)
        self.assertIn("REFERENCE_FUNCTIONAL PBE", pbe)
        self.assertNotIn("AUTO_BASIS", pbe)
        self.assertIn("&KIND Cl\n      BASIS_SET ccGRB-T-q7\n      POTENTIAL GTH-PBE-q7", mp2)
        self.assertIn("POTENTIAL_FILE_NAME POTENTIAL_UZH", mp2)
        self.assertIn("AUTO_BASIS RI_AUX LARGE", mp2)
        self.assertIn("ERI_METHOD GPW", mp2)
        self.assertNotIn("ERI_METHOD OS", mp2)
        self.assertNotIn("vdW_POTENTIAL", mp2)
        self.assertEqual(len(re.findall(r"&KIND ", mp2)), 4)
        sub = self.read("submit.sh")
        self.assertIn("for inp in %s %s; do" % (a, b), sub)
        self.assertIn("#SBATCH --ntasks=112\n#SBATCH --cpus-per-task=2\n#SBATCH --mem=0", sub)
        self.assertIn("generated at commit abc123", sub)
        coord = self.read("coord_E9_d-0.70.xyz").splitlines()
        self.assertEqual(coord[0], "5")
        self.assertEqual(coord[2].split(), ["Zn", "0.0000000000", "0.0000000000", "0.0000000000"])
        with open(os.path.join(self.out, "job.json")) as fh:
            self.assertEqual(json.load(fh)["calcs"][1]["level"], "mp2_ccgrb-t")

    def test_second_frame_coordinates(self):
        self.make([("E9", "+0.70", "pbe-d3_dzvp", 650, 65)])
        coord = self.read("coord_E9_d+0.70.xyz").splitlines()
        self.assertEqual(coord[2].split()[2], "3.0000000000")

    def test_errors(self):
        with self.assertRaises(ValueError):
            self.make([("E9", "-0.70", "b3lyp", 650, 65)])
        with tempfile.TemporaryDirectory() as t:
            self.out = os.path.join(t, "j1")
            with self.assertRaises(ValueError):
                self.make([("E9", "-0.50", "pbe-d3_dzvp", 650, 65)])
            self.out = os.path.join(t, "j2")
            with self.assertRaises(ValueError):
                self.make([("E9", "-0.70", "pbe-d3_dzvp", 650, 65)] * 2)

    def test_levels_listed(self):
        want = {"pbe-d3_dzvp", "mp2_ccgrb-t", "mp2_ccgrb-q", "rpa_ccgrb-t", "rpa_ccgrb-q"}
        for f in ("pbe", "revpbe", "blyp", "pbe0", "revpbe0", "b3lyp"):
            want.add("%s-d3_tzv2p" % f)
        for f in ("pbe0", "revpbe0", "b3lyp"):
            want.add("%s-d3_tzv2p_admm" % f)
        self.assertEqual(set(mk.LEVELS), want)

    def test_dft_levels(self):
        job = self.make([("E9", "-0.70", lv, 650, 65) for lv in
                         ("revpbe-d3_tzv2p", "b3lyp-d3_tzv2p", "revpbe0-d3_tzv2p_admm")])
        rev, b3, admm = [self.read(c["input"]) for c in job["calcs"]]
        self.assertIn("PARAMETRIZATION REVPBE", rev)
        self.assertIn("REFERENCE_FUNCTIONAL revPBE\n", rev)
        self.assertNotIn("&HF", rev)
        self.assertIn("&KIND Zn\n      BASIS_SET TZV2P-MOLOPT-PBE-GTH-q12\n"
                      "      POTENTIAL GTH-PBE-q12", rev)
        self.assertIn("&XC_FUNCTIONAL B3LYP", b3)
        self.assertIn("FRACTION 0.2\n", b3)
        self.assertIn("REFERENCE_FUNCTIONAL B3LYP", b3)
        self.assertNotIn("AUXILIARY_DENSITY_MATRIX_METHOD", b3)
        self.assertIn("SCALE_X 0.75", admm)
        self.assertIn("FRACTION 0.25\n", admm)
        self.assertIn("ADMM_TYPE ADMM2\n      EXCH_CORRECTION_FUNC PBEX", admm)
        self.assertIn("BASIS_SET_FILE_NAME BASIS_MOLOPT_UZH\n"
                      "    BASIS_SET_FILE_NAME BASIS_ADMM_UZH", admm)
        self.assertIn("BASIS_SET AUX_FIT admm-tzp-q7", admm)

    def test_wavefunction_levels(self):
        job = self.make([("E9", "-0.70", "mp2_ccgrb-q", 800, 60),
                         ("E9", "-0.70", "rpa_ccgrb-t", 800, 60)])
        mp2, rpa = [self.read(c["input"]) for c in job["calcs"]]
        self.assertIn("BASIS_SET ccGRB-Q-q12", mp2)
        self.assertIn("&RI_MP2", mp2)
        self.assertIn("&XC_FUNCTIONAL PBE", rpa)
        self.assertIn("&RI_RPA\n          MINIMAX_QUADRATURE TRUE\n"
                      "          QUADRATURE_POINTS 12\n"
                      "          &HF\n            FRACTION 1.0", rpa)
        self.assertIn("AUTO_BASIS RI_AUX LARGE", rpa)
        self.assertIn("ERI_METHOD GPW", rpa)
        self.assertNotIn("ERI_METHOD OS", rpa)
        self.assertNotIn("vdW_POTENTIAL", rpa)

    def test_parse_calc(self):
        self.assertEqual(mk.parse_calc("E1:-0.70:mp2_ccgrb-t:800:60"),
                         ("E1", "-0.70", "mp2_ccgrb-t", 800, 60))


if __name__ == "__main__":
    unittest.main()
