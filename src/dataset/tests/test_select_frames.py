"""select_frames.py on synthetic windows (standard library only).

Run: python3 -I -m unittest discover -s src/dataset/tests
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import select_frames as sf  # noqa: E402

SYM = ["O", "H", "Cl"]


def frame(step, tag, sym=SYM):
    """x of every atom = step, y = tag (window or part id), z = atom index."""
    lines = ["%5d" % len(sym), " i = %8d, time = %12.3f, E = %20.10f"
             % (step, 0.5 * step, -1.0 - step * 1e-6)]
    lines += ["  %-2s %18.10f %18.10f %18.10f" % (s, step, tag, j) for j, s in enumerate(sym)]
    return "\n".join(lines) + "\n"


def make_window(root, channel, d0, steps_by_src, tag, sym=SYM):
    """steps_by_src: list of step ranges; all but the last go to part1/, part2/, ..."""
    w = os.path.join(root, channel, "w%+.2f" % d0)
    os.makedirs(w)
    with open(os.path.join(w, "window.json"), "w") as fh:
        json.dump({"channel": channel, "delta0": d0}, fh)
    for i, steps in enumerate(steps_by_src):
        d = w if i == len(steps_by_src) - 1 else os.path.join(w, "part%d" % (i + 1))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, sf.POS), "w") as fh:
            for st in steps:
                fh.write(frame(st, tag + i, sym))
    return w


def read(path):
    with open(path) as fh:
        return fh.read()


def read_xyz(path):
    out = []
    with open(path) as fh:
        lines = fh.read().splitlines()
    k = 0
    while k < len(lines):
        n = int(lines[k])
        out.append((lines[k + 1], [l.split() for l in lines[k + 2:k + 2 + n]]))
        k += n + 2
    return out


class SelectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.steps = list(range(550, 1501, 50))

    def tearDown(self):
        self.tmp.cleanup()

    def out(self):
        return os.path.join(self.root, "sel")

    def test_order_steps_split_and_sequential_comments(self):
        w = [make_window(self.root, "E2", 0.4, [range(0, 1501)], 10),
             make_window(self.root, "E1", 0.0, [range(0, 1501)], 20),
             make_window(self.root, "E1", -0.4, [range(0, 1501)], 30)]
        s = sf.select(w, self.steps, [-0.4, 0.4], self.out())
        self.assertEqual(s["n_frames"], 60)
        self.assertEqual(s["counts"], {"E1": {"train": 20, "test": 20},
                                       "E2": {"train": 0, "test": 20}})
        fr = read_xyz(os.path.join(self.out(), "frames.xyz"))
        self.assertEqual(len(fr), 60)
        # order: E1 -0.4 (tag 30), E1 0.0 (tag 20), E2 0.4 (tag 10); steps ascending
        self.assertEqual([float(fr[k][1][0][2]) for k in (0, 20, 40)], [30.0, 20.0, 10.0])
        self.assertEqual([float(f[1][0][1]) for f in fr[:20]], [float(s) for s in self.steps])
        # comment = sequential index, as CP2K REFTRAJ counts the snapshots
        self.assertEqual([int(sf.STEP_RE.search(c).group(1)) for c, _ in fr],
                         list(range(1, 61)))
        rows = read(os.path.join(self.out(), "manifest.tsv")).splitlines()
        self.assertEqual(rows[1].split("\t")[:6], ["1", "E1", "-0.40", "test", "550", "275.0"])
        self.assertEqual(rows[21].split("\t")[3], "train")
        coord = read(os.path.join(self.out(), "COORD.xyz")).split()
        self.assertEqual(coord[:4], ["O", "550.0000000000", "30.0000000000", "0.0000000000"])

    def test_later_part_wins_on_repeated_steps(self):
        # part1 has 0-826, the window dir restarts at 800 (as E2 w-0.10)
        w = make_window(self.root, "E2", -0.1, [range(0, 827), range(800, 1501)], 40)
        sf.select([w], self.steps, [0.4], self.out())
        fr = read_xyz(os.path.join(self.out(), "frames.xyz"))
        tags = {int(float(f[1][0][1])): float(f[1][0][2]) for f in fr}
        self.assertEqual(tags[750], 40.0)   # only in part1
        self.assertEqual(tags[800], 41.0)   # in both: the later copy
        self.assertEqual(tags[1500], 41.0)
        rows = read(os.path.join(self.out(), "manifest.tsv")).splitlines()[1:]
        src = {int(r.split("\t")[4]): r.split("\t")[7] for r in rows}
        self.assertTrue(src[750].endswith(os.path.join("part1", sf.POS)))
        self.assertFalse(src[800].endswith(os.path.join("part1", sf.POS)))

    def test_incomplete_window_fails_or_is_skipped(self):
        full = make_window(self.root, "E3", 0.0, [range(0, 1501)], 50)
        part = make_window(self.root, "E3", 0.7, [range(0, 164)], 60)  # still running
        with self.assertRaises(ValueError):
            sf.select([full, part], self.steps, [0.4], self.out())
        self.assertFalse(os.path.exists(self.out()))
        s = sf.select([full, part], self.steps, [0.4], self.out(), skip_incomplete=True)
        self.assertEqual(s["n_frames"], 20)
        self.assertEqual(len(s["skipped"]), 1)

    def test_atom_order_mismatch_fails(self):
        a = make_window(self.root, "E1", 0.0, [range(0, 1501)], 1)
        b = make_window(self.root, "E2", 0.0, [range(0, 1501)], 2, sym=["H", "O", "Cl"])
        with self.assertRaises(ValueError):
            sf.select([a, b], self.steps, [0.4], self.out())

    def test_duplicate_window_fails(self):
        a = make_window(self.root, "E1", 0.0, [range(0, 1501)], 1)
        b = make_window(os.path.join(self.root, "v3"), "E1", 0.0, [range(0, 1501)], 2)
        with self.assertRaises(ValueError):
            sf.select([a, b], self.steps, [0.4], self.out())


if __name__ == "__main__":
    unittest.main()
