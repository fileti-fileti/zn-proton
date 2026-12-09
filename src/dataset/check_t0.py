#!/usr/bin/env python3
"""T0 check: legacy set-1 labels (positions 1001..1009, stride 2) recomputed vs the legacy run.

Rule (docs/dataset-umbrella-labels.md, fixed before the job ended): pass if for every frame
|dE| <= 1e-5 Ha and max |dF| <= 1e-4 Ha/bohr, |dF| the per-atom vector norm (stricter than
the largest component; both printed). Also: 5 frames labelled, same .ener step labels,
positions written by CP2K = input frames, no "SCF run NOT converged".
Self-test (2026-12-09): legacy dir against itself gives dE = dF = dx = 0.
Standard library only (Python >= 3.6):
  python3 -I src/dataset/check_t0.py runs/labels/umbrella-v1/tests/T0 ~/zinco-ml/reftraj/300/set-1
"""
import math, os, re, sys

t0, leg = sys.argv[1], sys.argv[2]
N, NAT = 5, 491
POS = [1001, 1003, 1005, 1007, 1009]          # 1-based positions in PRODUCTION-pos-1.xyz
TRAJ = os.path.join(leg, "PRODUCTION-pos-1.xyz")


def ener(path):
    rows = [l.split() for l in open(path) if l.strip() and not l.lstrip().startswith("#")]
    return [(int(r[0]), float(r[4])) for r in rows]


def out_energies(path):
    pat = re.compile(r"ENERGY\| Total FORCE_EVAL \( QS \) energy \[a\.u\.\]:\s+(\S+)")
    return [float(m.group(1)) for m in map(pat.search, open(path)) if m]


def forces(path, nframes):
    frames, cur, on = [], None, False
    for l in open(path):
        if l.lstrip().startswith("# Atom"):
            cur, on = [], True
        elif on and l.lstrip().startswith("SUM OF ATOMIC FORCES"):
            frames.append(cur); on = False
            if len(frames) == nframes:
                break
        elif on and l.strip():
            s = l.split()
            cur.append((s[2], float(s[3]), float(s[4]), float(s[5])))
    return frames


def xyz_frames(path, want):
    """Frames at the given 1-based positions -> list of (comment, [(el, x, y, z)])."""
    want, got, k = set(want), {}, 0
    with open(path) as fh:
        while len(got) < len(want):
            head = fh.readline()
            if not head.strip():
                break
            n = int(head); c = fh.readline(); k += 1
            at = [fh.readline() for _ in range(n)]
            if k in want:
                got[k] = (c.strip(), [(a.split()[0],) + tuple(map(float, a.split()[1:4])) for a in at])
    return [got[k] for k in sorted(got)]


ok = True
e_new, e_old = ener(os.path.join(t0, "REFTRAJ-1.ener")), ener(os.path.join(leg, "REFTRAJ-1.ener"))[:N]
print("frames labelled: %d of %d" % (len(e_new), N))
ok &= len(e_new) == N
print("step labels T0  :", [s for s, _ in e_new])
print("step labels old :", [s for s, _ in e_old])
ok &= [s for s, _ in e_new] == [s for s, _ in e_old]

eo_new = out_energies(os.path.join(t0, "REFTRAJ.out"))[:N]
eo_old = out_energies(os.path.join(leg, "REFTRAJ.out"))[:N]
f_new = forces(os.path.join(t0, "REFTRAJ-frc-1.xyz"), N)
f_old = forces(os.path.join(leg, "REFTRAJ-frc-1.xyz"), N)
p_new = xyz_frames(os.path.join(t0, "REFTRAJ-pos-1.xyz"), range(1, N + 1))
p_src = xyz_frames(TRAJ, POS)
ok &= len(eo_new) == len(eo_old) == len(f_new) == len(f_old) == len(p_new) == len(p_src) == N

print("%-5s %-14s %-12s %-12s %-12s %-12s" % ("frame", "E_old (Ha)", "dE .out", "dE .ener",
                                             "max|dF| vec", "max|dF| comp"))
for k in range(N):
    dEo = eo_new[k] - eo_old[k]
    dEe = e_new[k][1] - e_old[k][1]
    assert [a[0] for a in f_new[k]] == [a[0] for a in f_old[k]] and len(f_new[k]) == NAT
    vec = max(math.sqrt(sum((a[i] - b[i]) ** 2 for i in (1, 2, 3))) for a, b in zip(f_new[k], f_old[k]))
    comp = max(abs(a[i] - b[i]) for a, b in zip(f_new[k], f_old[k]) for i in (1, 2, 3))
    passed = abs(dEo) <= 1e-5 and vec <= 1e-4
    ok &= passed
    print("%-5d %-14.9f %-12.3e %-12.3e %-12.3e %-12.3e %s" % (k + 1, eo_old[k], dEo, dEe, vec, comp,
                                                            "pass" if passed else "FAIL"))
dx = max(abs(a[i] - b[i]) for (_, fa), (_, fb) in zip(p_new, p_src) for a, b in zip(fa, fb) for i in (1, 2, 3))
el = all([a[0] for a in fa] == [b[0] for b in fb] for (_, fa), (_, fb) in zip(p_new, p_src))
print("positions written by CP2K vs input frames %s: max |dx| = %.2e A, elements equal: %s" % (POS, dx, el))
print("source comments:", [c.split(",")[0] for c, _ in p_src])
ok &= el and dx <= 1e-6
out = open(os.path.join(t0, "REFTRAJ.out")).read()
nconv = out.count("SCF run NOT converged")
print("SCF run NOT converged: %d; stress tensor printed: %s" % (nconv, "STRESS|" in out or "STRESS TENSOR" in out))
ok &= nconv == 0
print("T0:", "PASS" if ok else "FAIL")
