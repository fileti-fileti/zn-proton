# Phase 0: proton transfers in the legacy AIMD, and the label level

**Status: Part A rule fixed 2026-12-01; Part B draft.** Phase 0 as redefined by the owner on 2026-12-01: (A)
audit of the 10 legacy AIMD runs for proton transfers (Q0a); (B) cluster benchmark of the
label level, in CP2K. The published model and its MLMD are not tested. Each part's reading
rule is fixed, with the date, at the owner's ok and never changed after its data are seen
(ADR-0017).

## Transfers considered
- **E1** Zn-OH2 -> O of a urea not bound to Zn: Zn-OH + uronium (main hypothesis).
- **E2** Zn-OH2 -> H2O: Zn-OH + H3O+ (should grow with the water content).
- **E3** Zn-OH2 -> Cl-: Zn-OH + HCl (thermal hydrolysis, HCl loss).
- **E4** relay: uronium or H3O+ passes a proton on (separates the pair).
- Monitored, not targets: olation (Zn-OH-Zn), urea decomposition, H2 or hydride.

## Part A. Q0a: audit of the legacy AIMD (rule fixed 2026-12-01)
Owner's ok, 2026-12-01: "Aplica os diffs e o Q0a." Fixed before any trajectory was read
for this purpose; never changed after the counts are seen.

### Question
How many proton transfers do the 10 legacy PBE-D3 AIMD runs hold, of which donor ->
acceptor type, at each temperature; and how many of the labelled frames hold a proton
away from its original molecule? Descriptive: no verdict, no rate.

### Data (read-only, ADR-0101)
- `~/zinco-ml/reftraj/{300,400,500}/set-*/PRODUCTION-pos-1.xyz`: positions every MD step
  (0.5 fs), cubic cell 17.8594 Å, NVT; 491 atoms (`docs/legacy-dataset.md`).
- Labelled frames: the snapshots evaluated in each set's `REFTRAJ` run
  (`REFTRAJ-pos-1.xyz`, `REFTRAJ-1.ener`). Which of them entered training or test is open
  (`docs/legacy-dataset.md`, points 1 and 8); the counts are reported per set, so the
  mapping can be applied later.
- Frame order: by the time in each frame's comment line. Repeated times (restart overlap)
  keep the later copy, which is the continued trajectory; gaps are reported.

### Method
- **Hosts.** In every frame, each H is assigned to its nearest heavy atom (minimum image)
  among O, N, Cl, Zn and C. Classes: O_wZn (water O bound to Zn), O_w (other water O),
  O_uZn (urea O bound to Zn), O_u (other urea O), N_u, Cl; Zn and C only as artefact
  hosts. "Bound to Zn": d(Zn-O) below the first minimum of the Zn-O g(r) for that O type,
  computed once from all frames of the five 300 K runs.
- **Reference owner.** The host of each H in the first frame of its run.
- **Event.** An H changes host and keeps the new host for at least **τ_min = 100 fs**
  (200 steps). t0 = first frame with the new host. Counts at 50 fs and 200 fs are also
  reported, as sensitivity; the 100 fs counts are the result.
- **Per event:** run, temperature, t0, donor and acceptor classes, hydroxide survival
  (time until the donor O holds two H again for ≥ τ_min, or the run ends), whether the
  donor O is bound to Zn at t0.
- **Frame level.** A frame "holds a transferred proton" if any H is hosted away from its
  reference owner. Counted over all frames and over the labelled frames, per run.
- **Health flags (frames counted):** any H-H < 1.0 Å (H2 is 0.74 Å; the shortest
  intramolecular H-H here, in water, is ~1.5 Å); any H hosted by Zn or C; any urea N or O
  more than 2.0 Å from its reference C (urea C-N and C=O bonds are ~1.3–1.4 Å and
  ~1.25 Å), as a flag for urea decomposition.

### Output and reading
- Table per temperature and per run: frames and time scanned, events by donor ->
  acceptor class (100 fs; 50 and 200 fs as sensitivity), frames holding a transferred
  proton (all and labelled), health-flag frames. List of events with frame indices.
- Reading: counts only. Zero events means "none in the time scanned at PBE-D3", not
  "impossible". Events found are PBE-D3 behaviour; whether PBE-D3 is right is Part B.
- Claim: `docs/claims.md` ID-1 (pending).

### Checks before the real data
- Unit tests on synthetic trajectories: a 150 fs host change counts as one event, a
  50 fs change does not, an H crossing the periodic boundary counts once, restart overlap
  is removed.
- On each real run: the first frame gives zero host changes and 230 H.

### How to run
- Code: `analysis/phase0/q0a_audit.py` with tests in `analysis/phase0/tests/` (numpy and
  MDAnalysis from the `analysis` conda env on neumann, activated explicitly; `scripts/`
  stays stdlib-only).
- Interactive on the neumann headnode; no jobs. Commit recorded, clean tree, output in
  `runs/phase0/q0a/`, registered in `results/phase0-q0a-audit/`.

## Part B. Cluster benchmark of the label level (to be drafted)
CP2K only (owner, 2026-12-01). Reactions E1–E3 in Zn clusters (reaction energy, barrier
along δ = d(O_D-H) - d(O_A-H)); a ladder from PBE-D3 (DZVP, TZV2P) through revPBE-D3,
r2SCAN-D3, ADMM or full hybrids (PBE0-D3, revPBE0-D3, B3LYP-D3) up to RI-MP2 or RPA with
ccGRB-T/Q; experimental anchors (gas-phase proton affinities, NIST). The tolerance and the
claim (ID-2) are fixed before any run. Jobs: ask first.
