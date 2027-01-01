#!/usr/bin/env python3
"""E0s of the fine-tuning: label-level atoms plus one constant (docs/training-protocol.md, E0s).

MACE (0.3.15) starts a naive fine-tuning from the foundation's interaction energy and the E0s it
is given, so the starting energy of a frame is
  E_start = E_foundation - sum_i E0_foundation(i) + sum_i E0_atom(i)
and E0(element) = E0_atom(element) + c, c = mean over the training frames of
(E_label - E_start)/N.

Input:
  --split       split_train.py output dir (train.xyz, valid.xyz: the labels);
  --pred-train, --pred-valid   the same frames evaluated with the unchanged foundation model:
                  python -m mace.cli.eval_configs --configs <split>/train.xyz --model <foundation> \\
                      --output <file> --device cuda --batch_size 2
  --foundation  that model (its E0s are read with torch);
  --atoms       the six CP2K outputs atom_<El>.out (make_atom_refs.py): one energy, SCF
                converged, PROGRAM ENDED.
Checks (any failure: nothing is written, exit 1): predictions and labels are the same frames
(number, elements, positions within 1e-6 A); starting energy RMSE on valid.xyz below 0.5 eV/atom.

Output: --out, a new dir (clean tree; commit recorded): E0s.json for `mace_run_train --E0s`
(keys: atomic numbers; eV) and shift.json (c, the E0s it came from, the starting errors).
The starting errors on valid.xyz are what MACE must print in its "Initial:" log line. By
construction c brings the mean error to zero, so only that line shows that MACE used these E0s
and this model: compare the two in the timing job.
Needs torch and MACE to read the model (mace_env); the rest is standard library.
From the repo root:
  python src/train/shift_e0s.py --split runs/train/v1/data --pred-train ... --pred-valid ... \\
      --foundation ... --atoms .../atom_{H,N,O,Cl,Zn}.out .../atom_C.out --out runs/train/v1/e0s
"""
import argparse
import datetime
import json
import math
import os
import re
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "dataset")]
from build_dataset import field  # noqa: E402
from check_labels import QS  # noqa: E402
from export_labels import HARTREE_EV, rel  # noqa: E402
from label_map import ERRORS, git_state  # noqa: E402
from select_frames import sha256  # noqa: E402
from split_train import blocks, check_sum  # noqa: E402

Z = {"H": 1, "C": 6, "N": 7, "O": 8, "Cl": 17, "Zn": 30}
DX_MAX = 1e-6    # A; ASE writes 8 decimals
START_MAX = 0.5  # eV/atom, protocol
PRED = ("MACE_energy", "MACE_forces")  # eval_configs default prefix


def columns(comment):
    """Properties of an extxyz comment -> {name: first column}."""
    p, col, out = field(comment, "Properties").split(":"), 0, {}
    for name, n in zip(p[0::3], p[2::3]):
        out[name], col = col, col + int(n)
    return out


def frames(labels, pred):
    """Two extxyz files of the same frames -> iterator of (comment, elements, positions, label
    energy, predicted energy, label forces, predicted forces); eV, A."""
    a, b, k = blocks(labels), blocks(pred), 0
    while True:
        fa, fb = next(a, None), next(b, None)
        k += 1
        if fa is None and fb is None:
            return
        if fa is None or fb is None or len(fa[1]) != len(fb[1]):
            raise ValueError("%s: not the frames of %s (frame %d)" % (pred, labels, k))
        ca, cb = columns(fa[0]), columns(fb[0])
        la, lb = [l.split() for l in fa[1]], [l.split() for l in fb[1]]

        def vec(rows, c):
            return [(float(r[c]), float(r[c + 1]), float(r[c + 2])) for r in rows]
        el, xa, xb = [r[ca["species"]] for r in la], vec(la, ca["pos"]), vec(lb, cb["pos"])
        if (el != [r[cb["species"]] for r in lb]
                or any(abs(u - v) > DX_MAX for p, q in zip(xa, xb) for u, v in zip(p, q))):
            raise ValueError("%s frame %d: elements or positions differ from %s"
                             % (pred, k, labels))
        yield (fa[0], el, xa, float(field(fa[0], "energy")), float(field(fb[0], PRED[0])),
               vec(la, ca["forces"]), vec(lb, cb[PRED[1]]))


def atom_energies(paths):
    """atom_<El>.out files -> {element: eV}; exactly the elements of Z."""
    out = {}
    for p in paths:
        m = re.match(r"^atom_([A-Z][a-z]?)\.out$", os.path.basename(p))
        with open(p) as fh:
            text = fh.read()
        e = QS.findall(text)
        if not m or m.group(1) in out or len(e) != 1 or "PROGRAM ENDED" not in text \
                or "NOT converged" in text:
            raise ValueError("%s: not one finished, converged atom_<El>.out per element" % p)
        out[m.group(1)] = float(e[0]) * HARTREE_EV
    if set(out) != set(Z):
        raise ValueError("atoms %s, need %s" % (sorted(out), sorted(Z)))
    return out


def foundation_e0s(path):
    """MACE model file -> {element: eV}; one head only."""
    import torch
    m = torch.load(path, map_location="cpu", weights_only=False)
    e = m.atomic_energies_fn.atomic_energies.detach().double().reshape(-1).tolist()
    zs = [int(z) for z in m.atomic_numbers]
    if len(e) != len(zs):
        raise ValueError("%s: %d E0s for %d elements (several heads?)" % (path, len(e), len(zs)))
    return {el: e[zs.index(z)] for el, z in Z.items()}


def residuals(labels, pred, e0_atom, e0_found):
    """-> ([(E_label - E_start)/N per frame], force RMSE); eV/atom, eV/A."""
    res, s, n = [], 0.0, 0
    for _, el, _, e_lab, e_pred, f_lab, f_pred in frames(labels, pred):
        start = e_pred + sum(e0_atom[x] - e0_found[x] for x in el)
        res.append((e_lab - start) / len(el))
        s += sum((u - v) ** 2 for p, q in zip(f_lab, f_pred) for u, v in zip(p, q))
        n += 3 * len(el)
    return res, math.sqrt(s / n)


def rms(x):
    return math.sqrt(sum(v * v for v in x) / len(x))


def main(argv=None, read_e0s=foundation_e0s):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--split", required=True)
    ap.add_argument("--pred-train", required=True)
    ap.add_argument("--pred-valid", required=True)
    ap.add_argument("--foundation", required=True)
    ap.add_argument("--atoms", required=True, nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    commit, dirty = git_state()
    if dirty or os.path.exists(a.out):
        print("refusing: %s" % ("the repo tree is dirty (commit first)" if dirty
                                else a.out + " exists"), file=sys.stderr)
        return 1
    try:
        for f in ("train.xyz", "valid.xyz"):
            check_sum(a.split, f)
        atom, found = atom_energies(a.atoms), read_e0s(a.foundation)
        train, f_train = residuals(os.path.join(a.split, "train.xyz"), a.pred_train, atom, found)
        valid, f_valid = residuals(os.path.join(a.split, "valid.xyz"), a.pred_valid, atom, found)
    except ERRORS as e:
        print("FAIL %s: %s" % (type(e).__name__, e))
        return 1
    c = sum(train) / len(train)
    start = {"train": {"frames": len(train), "energy_RMSE_eV_per_atom": rms([r - c for r in train]),
                       "force_RMSE_eV_per_A": f_train},
             "valid": {"frames": len(valid), "energy_RMSE_eV_per_atom": rms([r - c for r in valid]),
                       "force_RMSE_eV_per_A": f_valid}}
    v = start["valid"]
    print("c = %.6f eV/atom (%d training frames); energy RMSE on valid without it: %.4f eV/atom"
          % (c, len(train), rms(valid)))
    print("expected in the MACE log: Initial: RMSE_E_per_atom=%8.2f meV, RMSE_F=%8.2f meV / A"
          % (1e3 * v["energy_RMSE_eV_per_atom"], 1e3 * v["force_RMSE_eV_per_A"]))
    if v["energy_RMSE_eV_per_atom"] >= START_MAX:
        print("FAIL starting energy error: limit %.1f eV/atom" % START_MAX)
        return 1
    e0s = {el: atom[el] + c for el in Z}
    os.makedirs(a.out)
    with open(os.path.join(a.out, "E0s.json"), "w") as fh:
        json.dump({str(Z[el]): e for el, e in e0s.items()}, fh, indent=1)
        fh.write("\n")
    inputs = [a.foundation, a.pred_train, a.pred_valid] + a.atoms \
        + [os.path.join(a.split, f) for f in ("train.xyz", "valid.xyz")]
    with open(os.path.join(a.out, "shift.json"), "w") as fh:
        json.dump({"argv": [rel(__file__)] + (sys.argv[1:] if argv is None else list(argv)),
                   "commit": commit, "host": socket.gethostname(),
                   "date": datetime.datetime.now().isoformat(timespec="seconds"),
                   "c_eV_per_atom": c, "E0_atom_eV": atom, "E0_foundation_eV": found,
                   "E0_eV": e0s, "hartree_eV": HARTREE_EV, "start": start,
                   "sha256": {rel(p): sha256(p) for p in inputs}}, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("wrote %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
