"""make_cluster_job.py on a synthetic cluster file (stdlib only).

Run: python3 -I -m unittest discover -s src/partb/tests
"""
import argparse
import hashlib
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
        self.assertEqual(a, "E9_d-0.70_pbe-d3_dzvp_c650-65.inp")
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

    def test_amd_host(self):
        job = mk.make(self.cl, [("E9", "-0.70", "pbe-d3_dzvp", 650, 65),
                                ("E9", "-0.70", "pbe0-d3_tzv2p_admm", 800, 60)],
                      6.0, self.out, "pB-amd", "abc123", "1-00:00:00", "amd", "n10")
        sub = self.read("submit.sh")
        self.assertIn("#SBATCH --partition=batch\n#SBATCH --nodes=1\n#SBATCH --nodelist=n10\n"
                      "#SBATCH --exclusive\n#SBATCH --ntasks=96\n#SBATCH --cpus-per-task=1\n"
                      "#SBATCH --mem=0\n#SBATCH --time=1-00:00:00\n", sub)
        self.assertIn('[[ $sib == "0,$nc" ]] || { echo', sub)
        self.assertIn("  taskset -c 0-$((nc - 1)) mpirun -np $nc --bind-to none --mca "
                      "opal_set_max_sys_limits 1 --mca btl ^openib cp2k.psmp", sub)
        self.assertNotIn("SLURM_CPUS_PER_TASK", sub)
        self.assertEqual((job["host"], job["nodelist"]), ("amd", "n10"))
        # the same inputs as on n12
        with tempfile.TemporaryDirectory() as t:
            n12 = os.path.join(t, "n12")
            mk.make(self.cl, [("E9", "-0.70", "pbe0-d3_tzv2p_admm", 800, 60)], 6.0, n12,
                    "pB-n12", "abc123", "1-00:00:00")
            name = "E9_d-0.70_pbe0-d3_tzv2p_admm_c800-60.inp"
            with open(os.path.join(n12, name)) as fh:
                self.assertEqual(fh.read(), self.read(name))

    def test_amd_refusals(self):
        bad = [("amd", None, "pbe-d3_dzvp"), ("amd", "n08", "pbe-d3_dzvp"),
               ("amd", "n10", "pbe0-d3_tzv2p"), ("amd", "n11", "b3lyp-d3_tzv2p"),
               ("amd", "n10", "mp2_ccgrb-t"), ("amd", "n10", "rpa_ccgrb-t"),
               ("amd", "n10", "hf_ccgrb-t"), ("n12", "n10", "pbe-d3_dzvp"), ("x", None, "pbe-d3_dzvp")]
        for host, node, level in bad:
            with self.assertRaises(ValueError, msg=(host, node, level)):
                mk.make(self.cl, [("E9", "-0.70", level, 800, 60)], 6.0, self.out, "x", "abc",
                        "1:00:00", host, node)
            self.assertFalse(os.path.exists(self.out))
        for level in ("pbe-d3_tzv2p", "revpbe-d3_tzv2p", "blyp-d3_tzv2p", "revpbe0-d3_tzv2p_admm",
                      "b3lyp-d3_tzv2p_admm"):
            mk.check_host("amd", "n11", [level])

    def test_n09_walltime(self):
        for w in ("10:00:01", "11:00:00", "1-00:00:00", "10:00", None):
            with self.assertRaises(ValueError, msg=w):
                mk.check_host("amd", "n09", ["pbe-d3_dzvp"], w)
        mk.check_host("amd", "n09", ["pbe0-d3_tzv2p_admm"], "10:00:00")
        mk.check_host("amd", "n09", ["pbe0-d3_tzv2p_admm"], "0-09:30:00")
        self.assertEqual(mk.walltime_s("2-01:02:03"), 2 * 86400 + 3723)

    def test_n12s_host(self):
        calcs = [("E9", "-0.70", "pbe-d3_tzv2p", 800, 60),
                 ("E9", "-0.70", "pbe0-d3_tzv2p_admm", 800, 60, {"pairlist": "full"})]
        job = mk.make(self.cl, calcs, 6.0, self.out, "pB-n12s", "abc123", "2:00:00", "n12s")
        sub = self.read("submit.sh")
        self.assertIn("#SBATCH --partition=EPYC_9734\n#SBATCH --nodes=1\n#SBATCH --nodelist=n12\n"
                      "#SBATCH --ntasks=16\n#SBATCH --cpus-per-task=1\n#SBATCH --mem=0\n"
                      "#SBATCH --time=2:00:00\n", sub)
        self.assertNotIn("--exclusive", sub)
        self.assertIn("export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK", sub)
        self.assertEqual((job["host"], job["nodelist"]), ("n12s", "n12"))
        self.assertEqual(job["layout"], "16 MPI x 1 OpenMP on n12, shared node, --mem=0")
        # the same inputs as on n12
        with tempfile.TemporaryDirectory() as t:
            n12 = os.path.join(t, "n12")
            mk.make(self.cl, calcs, 6.0, n12, "pB-n12", "abc123", "1-00:00:00")
            for c in job["calcs"]:
                with open(os.path.join(n12, c["input"])) as fh:
                    self.assertEqual(fh.read(), self.read(c["input"]))
        # n12 itself unchanged
        self.assertIn("#SBATCH --ntasks=112\n#SBATCH --cpus-per-task=2\n", mk.HEAD["n12"])

    def test_n12s_refusals(self):
        for node, level in (("n10", "pbe-d3_tzv2p"), (None, "pbe0-d3_tzv2p"),
                            (None, "mp2_ccgrb-t"), (None, "hf_ccgrb-t"), (None, "rpa_ccgrb-t")):
            with self.assertRaises(ValueError, msg=(node, level)):
                mk.check_host("n12s", node, [level])
        mk.check_host("n12s", "n12", ["pbe-d3_tzv2p", "b3lyp-d3_tzv2p_admm"])
        big = os.path.join(self.tmp.name, "big")
        os.makedirs(big)
        with open(os.path.join(big, "E8.xyz"), "w") as fh:
            fh.write("11\nchannel=E8 grid=-0.70 window=w-0.70 step=1 delta=-0.7 charge=0 "
                     "multiplicity=1\n" + "".join("H %d.0 0.0 0.0\n" % i for i in range(11)))
        with self.assertRaises(ValueError):
            mk.make(big, [("E8", "-0.70", "pbe-d3_tzv2p", 800, 60)], 6.0, self.out, "x",
                    "abc", "1:00:00", "n12s")
        self.assertFalse(os.path.exists(self.out))

    def test_pairlist(self):
        calc = mk.parse_calc("E9:-0.70:pbe0-d3_tzv2p_admm:800:60:pairlist=full")
        self.assertEqual(calc[5], {"pairlist": "full"})
        job = self.make([("E9", "-0.70", "pbe0-d3_tzv2p_admm", 800, 60), calc])
        names = [c["input"] for c in job["calcs"]]
        self.assertEqual(names[1], "E9_d-0.70_pbe0-d3_tzv2p_admm_c800-60_pl.inp")
        plain, pl = [self.read(n) for n in names]
        self.assertNotIn("MIN_PAIR_LIST_RADIUS", plain)
        self.assertEqual(plain.replace("_c800-60\n", "_c800-60_pl\n")
                         .replace("      EPS_DEFAULT 1.0E-12\n    &END QS",
                                  "      EPS_DEFAULT 1.0E-12\n      MIN_PAIR_LIST_RADIUS -1\n"
                                  "    &END QS"), pl)
        for bad in ("pairlist=", "pairlist=yes"):
            with self.assertRaises(argparse.ArgumentTypeError):
                mk.parse_calc("E9:-0.70:pbe-d3_dzvp:650:65:" + bad)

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
        want = {"pbe-d3_dzvp", "mp2_ccgrb-t", "mp2_ccgrb-q", "rpa_ccgrb-t", "rpa_ccgrb-q",
                "hf_ccgrb-t", "hf_ccgrb-q"}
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
                         ("E1", "-0.70", "mp2_ccgrb-t", 800, 60, {}))
        self.assertEqual(mk.parse_calc("E1:-0.70:rpa_ccgrb-t:800:60:margin=8,ri=MEDIUM,"
                                       "wgpw=450/50,quad=16")[5],
                         {"margin": 8.0, "ri": "MEDIUM", "wgpw": [450, 50], "quad": 16})
        for bad in ("E1:-0.70:mp2_ccgrb-t:800:60:ri=HUGE", "E1:-0.70:mp2_ccgrb-t:800:60:wgpw=450",
                    "E1:-0.70:mp2_ccgrb-t:800:60:foo=1", "E1:-0.70:mp2_ccgrb-t:800:60:quad=0",
                    "E1:-0.70:mp2_ccgrb-t:800:60:quad=8,quad=12", "E1:-0.70:mp2_ccgrb-t:800"):
            with self.assertRaises(argparse.ArgumentTypeError):
                mk.parse_calc(bad)

    def test_hf_level(self):
        job = self.make([("E9", "-0.70", "hf_ccgrb-t", 800, 60)])
        hf = self.read(job["calcs"][0]["input"])
        self.assertIn("&XC_FUNCTIONAL NONE", hf)
        self.assertIn("&HF\n        FRACTION 1.0", hf)
        self.assertIn("BASIS_SET ccGRB-T-q12", hf)
        for s in ("WF_CORRELATION", "AUTO_BASIS", "vdW_POTENTIAL"):
            self.assertNotIn(s, hf)

    def test_options(self):
        job = self.make([("E9", "-0.70", "pbe-d3_tzv2p", 800, 60, {"margin": 8.0}),
                         ("E9", "-0.70", "mp2_ccgrb-t", 800, 60),
                         ("E9", "-0.70", "mp2_ccgrb-t", 800, 60,
                          {"ri": "MEDIUM", "wgpw": [450, 50]}),
                         ("E9", "-0.70", "rpa_ccgrb-t", 800, 60, {"quad": 16})])
        names = [c["input"] for c in job["calcs"]]
        self.assertEqual(names, ["E9_d-0.70_pbe-d3_tzv2p_c800-60_m8.inp",
                                 "E9_d-0.70_mp2_ccgrb-t_c800-60.inp",
                                 "E9_d-0.70_mp2_ccgrb-t_c800-60_riM_w450-50.inp",
                                 "E9_d-0.70_rpa_ccgrb-t_c800-60_q16.inp"])
        # 4.75 + 2 x 8 = 20.75 -> 21.0; the default margin (6) keeps 17.0
        self.assertEqual([c["edge_A"] for c in job["calcs"]], [21.0, 17.0, 17.0, 17.0])
        self.assertEqual([c["margin_A"] for c in job["calcs"]], [8.0, 6.0, 6.0, 6.0])
        m8, plain, opt, rpa = [self.read(n) for n in names]
        self.assertIn("ABC 21.0 21.0 21.0", m8)
        self.assertNotIn("WFC_GPW", plain)
        self.assertEqual(plain.replace("_c800-60\n", "_c800-60_riM_w450-50\n")
                         .replace("RI_AUX LARGE", "RI_AUX MEDIUM")
                         .replace("ERI_METHOD GPW\n", "ERI_METHOD GPW\n          &WFC_GPW\n"
                                  "            CUTOFF 450\n            REL_CUTOFF 50\n"
                                  "          &END WFC_GPW\n"), opt)
        self.assertIn("QUADRATURE_POINTS 16\n", rpa)
        self.assertNotIn("QUADRATURE_POINTS 12", rpa)

    def test_hfxmem(self):
        calc = mk.parse_calc("E9:-0.70:pbe0-d3_tzv2p:800:60:pairlist=full,hfxmem=11500")
        self.assertEqual(calc[5], {"pairlist": "full", "hfxmem": 11500})
        self.assertEqual(mk.suffix(calc[5]), "_pl_hm11500")
        for level in ("pbe0-d3_tzv2p", "b3lyp-d3_tzv2p_admm", "mp2_ccgrb-t", "rpa_ccgrb-t"):
            ref = mk.level_text(level, {})
            new = mk.level_text(level, {"hfxmem": 11500})
            self.assertEqual(new[0], ref[0])
            self.assertEqual(new[1], ref[1].replace("MAX_MEMORY 6000\n", "MAX_MEMORY 11500\n"))
            self.assertNotEqual(new[1], ref[1])
        with self.assertRaises(ValueError):
            mk.level_text("pbe-d3_tzv2p", {"hfxmem": 11500})
        for bad in ("hfxmem=0", "hfxmem=", "hfxmem=x"):
            with self.assertRaises(ValueError):
                mk.parse_options(bad)

    def test_maxscf(self):
        calc = mk.parse_calc("E9:-0.70:pbe-d3_dzvp:650:65:maxscf=300")
        self.assertEqual(calc[5], {"maxscf": 300})
        job = self.make([("E9", "-0.70", "pbe-d3_dzvp", 650, 65), calc])
        names = [c["input"] for c in job["calcs"]]
        self.assertEqual(names[1], "E9_d-0.70_pbe-d3_dzvp_c650-65_s300.inp")
        plain, s300 = [self.read(n) for n in names]
        self.assertIn("      MAX_SCF 100\n", plain)
        self.assertEqual(plain.replace("_c650-65\n", "_c650-65_s300\n")
                         .replace("      MAX_SCF 100\n", "      MAX_SCF 300\n"), s300)
        self.assertIn("        MAX_SCF 200\n", s300)   # outer loop unchanged

    def test_restart(self):
        wfn = os.path.join(self.tmp.name, "x.wfn")
        with open(wfn, "wb") as fh:
            fh.write(b"\x00\x01wfn")
        calc = mk.parse_calc("E9:-0.70:pbe0-d3_tzv2p_admm:800:60:restart=" + wfn)
        self.assertEqual(calc[5], {"restart": wfn})
        job = self.make([("E9", "-0.70", "pbe0-d3_tzv2p_admm", 800, 60), calc])
        names = [c["input"] for c in job["calcs"]]
        self.assertEqual(names[1], "E9_d-0.70_pbe0-d3_tzv2p_admm_c800-60_r.inp")
        plain, rst = [self.read(n) for n in names]
        self.assertIn("      SCF_GUESS ATOMIC\n", plain)
        self.assertNotIn("WFN_RESTART", plain)
        self.assertEqual(plain.replace("_c800-60\n", "_c800-60_r\n")
                         .replace("    CHARGE", "    WFN_RESTART_FILE_NAME guess_x.wfn\n    CHARGE")
                         .replace("SCF_GUESS ATOMIC", "SCF_GUESS RESTART"), rst)
        with open(os.path.join(self.out, "guess_x.wfn"), "rb") as fh:
            self.assertEqual(fh.read(), b"\x00\x01wfn")
        self.assertEqual(job["calcs"][1]["restart_from"], wfn)
        self.assertEqual(job["calcs"][1]["restart_sha256"],
                         hashlib.sha256(b"\x00\x01wfn").hexdigest())
        self.assertNotIn("restart_from", job["calcs"][0])

    def test_restart_missing(self):
        with self.assertRaises(ValueError):
            self.make([("E9", "-0.70", "pbe-d3_dzvp", 650, 65,
                        {"restart": os.path.join(self.tmp.name, "none.wfn")})])

    def test_option_errors(self):
        for calc in (("E9", "-0.70", "mp2_ccgrb-t", 800, 60, {"quad": 16}),
                     ("E9", "-0.70", "pbe-d3_tzv2p", 800, 60, {"ri": "SMALL"}),
                     ("E9", "-0.70", "hf_ccgrb-t", 800, 60, {"wgpw": [300, 50]})):
            with tempfile.TemporaryDirectory() as t:
                self.out = os.path.join(t, "j")
                with self.assertRaises(ValueError):
                    self.make([calc])


if __name__ == "__main__":
    unittest.main()
