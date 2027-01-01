#!/usr/bin/env python3
"""Errors of the trained models against their labels, and the ID-7 verdict
(docs/training-protocol.md, Reading rule, fixed 2026-12-31).

Input: --labels, test.xyz of dataset v2, and --pred NAME=FILE, one per seed, each written by
  python -m mace.cli.eval_configs --configs <test.xyz> --model <model> --output <FILE> \\
      --device cuda --batch_size 2
The first --pred takes the verdict (seed 1, or the seed that replaces it).
Error = model - label. Per seed:
  1. force RMSE over components, per config_type and element, and pooled over the legacy frames;
  2. energy per config_type: RMSE, standard deviation of the error and of the labels (1/n);
  3. delta-force bias b of each window: mean over its frames of the error of
     F_d = F_H . g/|g|^2, g = grad_H d, d = d(D-H) - d(A-H), minimum image; SE = standard
     deviation (n - 1) of the means of 5 blocks of 4 consecutive frames, over sqrt(5);
  4. per channel, mean energy error at delta0 = +0.40 minus at -0.40 (reported, no verdict).
Verdict: adequate if the legacy force RMSE <= 31 meV/A and |b| + 2 SE <= 43 meV/A in the six
windows; not adequate if the RMSE > 31 or |b| - 2 SE > 43 in any window; else inconclusive.
Checks (any failure: nothing is written, exit 1): predictions and labels are the same frames;
the D, H, A atoms have the expected elements. No verdict unless the labels have the shape of the
protocol's test set (723 legacy frames, six windows of 20): a rehearsal on valid.xyz gives none.

The test set is read once, after the three trainings, with this script committed.
Output: --out, a new dir (clean tree; commit recorded): report.txt (also printed), report.json.
Standard library only (Python >= 3.6). From the repo root:
  python3 -I src/train/eval_model.py --labels runs/dataset/v2/test.xyz \\
      --pred seed-1=... seed-2=... seed-3=... --out runs/train/v1/eval
"""
import argparse
import datetime
import json
import math
import os
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "dataset")]
from build_dataset import field  # noqa: E402
from export_labels import rel  # noqa: E402
from label_map import ERRORS, git_state  # noqa: E402
from select_frames import sha256  # noqa: E402
from shift_e0s import frames, rms  # noqa: E402

# channel: (donor, H, acceptor), 0-based, and their elements (phase0-event-audit.md, Part C)
PAIRS = {"E1": ((392, 394, 25), ("O", "H", "O")), "E2": ((431, 433, 419), ("O", "H", "O")),
         "E3": ((440, 441, 460), ("O", "H", "Cl"))}
DELTA0 = (-0.4, 0.4)
BLOCKS, PER_BLOCK = 5, 4
LEGACY_FRAMES = 723
RMSE_MAX, BIAS_MAX = 31.0, 43.0  # meV/A
EV_KCAL = 23.060548  # kcal/mol per eV


def mean(x):
    return sum(x) / len(x)


def delta_force_error(x, df, pair, cell):
    """Error of F_d for one frame: df(H) . g/|g|^2 (same unit as df)."""
    def unit(i, j):  # from i to j, nearest image
        v = [b - a - c * round((b - a) / c) for a, b, c in zip(x[i], x[j], cell)]
        r = math.sqrt(sum(u * u for u in v))
        return [u / r for u in v]
    d, h, a = pair
    g = [u - v for u, v in zip(unit(d, h), unit(a, h))]
    return sum(u * v for u, v in zip(df[h], g)) / sum(u * u for u in g)


def block_se(values):
    """SE of the mean from BLOCKS blocks of PER_BLOCK; None for another number of values."""
    if len(values) != BLOCKS * PER_BLOCK:
        return None
    m = [mean(values[i:i + PER_BLOCK]) for i in range(0, len(values), PER_BLOCK)]
    return math.sqrt(sum((v - mean(m)) ** 2 for v in m) / (BLOCKS - 1) / BLOCKS)


def verdict(rmse, windows):
    """Legacy force RMSE and [(b, SE)] in meV/A -> the word of the reading rule."""
    if rmse > RMSE_MAX or any(abs(b) - 2 * se > BIAS_MAX for b, se in windows):
        return "not adequate"
    if all(abs(b) + 2 * se <= BIAS_MAX for b, se in windows):
        return "adequate"
    return "inconclusive"


def errors(labels, pred):
    """One prediction file -> its quantities 1-4 (meV, A, kcal/mol)."""
    sq, en, win = {}, {}, {}
    for comment, el, x, e_lab, e_pred, f_lab, f_pred in frames(labels, pred):
        config = field(comment, "config_type")
        df = [tuple(v - u for u, v in zip(p, q)) for p, q in zip(f_lab, f_pred)]
        keys = [(config,)] + ([("legacy",)] if config.startswith("legacy_") else [])
        for s, d in zip(el, df):
            d2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2
            for k in keys:
                for what in (s, "all"):
                    acc = sq.setdefault(k[0], {}).setdefault(what, [0.0, 0])
                    acc[0] += d2
                    acc[1] += 3
        en.setdefault(config, []).append((e_pred - e_lab, e_lab, len(el)))
        if config.startswith("umbrella_"):
            ch = field(comment, "channel")
            pair, want = PAIRS[ch]
            if tuple(el[i] for i in pair) != want:
                raise ValueError("%s atoms %s are not %s" % (ch, pair, want))
            cell = [float(v) for v in field(comment, "Lattice").split()][0::4]
            win.setdefault((ch, float(field(comment, "delta0"))), []).append(
                (int(field(comment, "step")), delta_force_error(x, df, pair, cell),
                 e_pred - e_lab))
    forces = {c: {s: 1e3 * math.sqrt(v / n) for s, (v, n) in d.items()} for c, d in sq.items()}
    energy = {}
    for c, rows in en.items():
        err, lab = [r[0] for r in rows], [r[1] for r in rows]
        per = [r[0] / r[2] for r in rows]
        energy[c] = {"frames": len(rows), "RMSE_meV_per_atom": 1e3 * rms(per),
                     "std_meV_per_atom": 1e3 * rms([v - mean(per) for v in per]),
                     "RMSE_eV": rms(err), "std_eV": rms([v - mean(err) for v in err]),
                     "labels_std_eV": rms([v - mean(lab) for v in lab]),
                     "labels_std_meV_per_atom": 1e3 * rms([v - mean(lab) for v in lab])
                     / rows[0][2]}
    windows, diff = [], {}
    for (ch, d0), rows in sorted(win.items()):
        rows.sort()
        f = [1e3 * r[1] for r in rows]
        windows.append({"channel": ch, "delta0": d0, "frames": len(rows), "b_meV_per_A": mean(f),
                        "SE_meV_per_A": block_se(f)})
    for ch in PAIRS:
        if all((ch, d0) in win for d0 in DELTA0):
            lo, hi = (mean([r[2] for r in win[ch, d0]]) for d0 in DELTA0)
            diff[ch] = EV_KCAL * (hi - lo)
    return {"force_RMSE_meV_per_A": forces, "energy": energy, "windows": windows,
            "energy_error_difference_kcal_per_mol": diff}


def is_test_set(r):
    """True if the frames have the shape of the protocol's test set."""
    n = sum(v["frames"] for c, v in r["energy"].items() if c.startswith("legacy_"))
    want = {(ch, d0, BLOCKS * PER_BLOCK) for ch in PAIRS for d0 in DELTA0}
    got = [(w["channel"], w["delta0"], w["frames"]) for w in r["windows"]]
    return n == LEGACY_FRAMES and len(got) == len(want) and set(got) == want


def table(result, first, word):
    """-> the report, as text."""
    out = []
    for name, r in result.items():
        f = r["force_RMSE_meV_per_A"]
        els = sorted({s for d in f.values() for s in d} - {"all"}) + ["all"]
        out += ["== %s" % name, "force RMSE (meV/A)",
                "%-14s" % "config_type" + "".join("%8s" % s for s in els)]
        out += ["%-14s" % c + "".join("%8.1f" % f[c][s] if s in f[c] else "%8s" % "-"
                                      for s in els) for c in sorted(f)]
        out += ["energy          frames  RMSE  std(error)  std(labels) meV/atom |  RMSE  "
                "std(error)  std(labels) eV/cell"]
        out += ["%-14s %7d %5.2f %11.2f %12.2f          | %5.3f %11.3f %12.3f"
                % (c, e["frames"], e["RMSE_meV_per_atom"], e["std_meV_per_atom"],
                   e["labels_std_meV_per_atom"], e["RMSE_eV"], e["std_eV"], e["labels_std_eV"])
                for c, e in sorted(r["energy"].items())]
        out += ["delta-force bias (meV/A)  frames      b     SE  |b|-2SE  |b|+2SE"]
        for w in r["windows"]:
            b, se = w["b_meV_per_A"], w["SE_meV_per_A"]
            out.append("%-4s delta0 %+5.2f %13d %6.1f " % (w["channel"], w["delta0"], w["frames"], b)
                       + ("      -" if se is None else "%6.1f %8.1f %8.1f"
                          % (se, abs(b) - 2 * se, abs(b) + 2 * se)))
        out += ["%s: mean energy error at +0.40 minus at -0.40: %.2f kcal/mol" % kv
                for kv in sorted(r["energy_error_difference_kcal_per_mol"].items())]
        out.append("")
    out.append("verdict (%s; limits %.0f and %.0f meV/A): %s" % (first, RMSE_MAX, BIAS_MAX, word))
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", required=True)
    ap.add_argument("--pred", required=True, nargs="+", metavar="NAME=FILE",
                    help="eval_configs outputs; the first one takes the verdict")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    preds = [p.partition("=")[::2] for p in a.pred]
    if any(not n or not f for n, f in preds) or len(dict(preds)) != len(preds):
        ap.error("--pred takes distinct NAME=FILE")
    commit, dirty = git_state()
    if dirty or os.path.exists(a.out):
        print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                else a.out + " exists"), file=sys.stderr)
        return 1
    try:
        result = {n: errors(a.labels, f) for n, f in preds}
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    first = preds[0][0]
    r = result[first]
    word = verdict(r["force_RMSE_meV_per_A"]["legacy"]["all"],
                   [(w["b_meV_per_A"], w["SE_meV_per_A"]) for w in r["windows"]]) \
        if is_test_set(r) else "none (not the protocol's test set)"
    text = table(result, first, word)
    print(text, end="")
    os.makedirs(a.out)
    with open(os.path.join(a.out, "report.txt"), "w") as fh:
        fh.write(text)
    with open(os.path.join(a.out, "report.json"), "w") as fh:
        json.dump({"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
                   "commit": commit, "host": socket.gethostname(),
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "sha256": {rel(p): sha256(p) for p in [a.labels] + [f for _, f in preds]},
                   "verdict": {"seed": first, "word": word}, "seeds": result},
                  fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("wrote %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
