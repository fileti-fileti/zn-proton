# Phase 0: proton transfers in the legacy AIMD, and the label level

**Status: Part A, B and D rules fixed 2026-12-01; Part C (seeds) in preparation.** Phase 0 as redefined by the owner on 2026-12-01: (A)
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

## Part B. Benchmark of the label level, E1-E3 (rule fixed 2026-12-01; amended 2026-12-11, 2026-12-14, 2026-12-29)
Owner's ok to the design, 2026-12-01: "Ok para a parte B." Order (owner): the E1 umbrella
seeds (Part C) run first; the benchmark uses their E1 frames. CP2K only.
Amended 2026-12-11, before any Part B job or result (owner: "ok, 2 kcal/mol e estende para
E2 e E3"): tolerance 2.0 kcal/mol (was 1.0); E2 and E3 added, with the same frame rule and
cluster rule and a verdict per channel. Claim ID-4 replaces ID-2.
Amended 2026-12-14, before any Part B production job (owner: "ok, aprovado"): r2SCAN-D3
dropped (no D3(BJ) parameters checked at the source); the RPA cross-check at ccGRB-T,
against RI-MP2 at ccGRB-T; numerical settings fixed from pB-T2 and pB-T2b (Settings,
below), with no further convergence test. Seen before this amendment: the pB-T2 benchmark
energies of the E1 δ = ±0.7 frames (journal 2026-12-12, 2026-12-13), MP2 and RPA at
ccGRB-T among them. Claim ID-5 replaces ID-4.
Amended 2026-12-29, before any Part B production RI-MP2 or RPA energy was read (owner: "ok,
escreve o diff da emenda com RI-MP2/ccGRB-T"): the reference is RI-MP2 at ccGRB-T alone, with
no T -> Q extrapolation. The libint of the CP2K module (cp2k/2024.1-gcc-12.2.0-iy4ur5k)
accepts angular momentum up to 4 (libint2_init.cc:157, `max_am <= 4`); all 27 ccGRB-Q
inputs of 4698 aborted at start on it. Seen before this amendment, besides the pB-T2
energies above: the pB-T4, T5 and T6 total energies of single frames (pbe0-ADMM and
PBE-D3/TZV2P; E1 δ -0.70, -0.50; E2 δ -0.70; E3 δ -0.70, +0.00, +0.70; journal 2026-12-17,
2026-12-24); the HF SCF iteration lines of the 3 RPA inputs that aborted in 4697 (journal
2026-12-29). Claim ID-6 replaces ID-5.

### Question
Which CP2K levels reproduce the reference energy profile of each channel (E1, E2, E3)
along δ within the tolerance, at the lowest cost? Since ADR-0102 the label level is fixed
(PBE-D3, DZVP-MOLOPT-SR-GTH); the benchmark measures its error.

### Frames and systems
- **Frames.** For each channel, from its Part C windows: for each δ in {-0.7, -0.5, -0.3,
  -0.15, 0, +0.15, +0.3, +0.5, +0.7} Å, the last frame of the window centred there (for
  ±0.15, which have no window: the window at ±0.1, then ±0.2) whose δ lies within 0.05 Å
  of the grid value; a grid value with no such frame is reported and left out. 9 frames
  per channel, 27 in all; ΔE(δ) is measured from the channel's δ = -0.7 frame.
- **Cluster (main test).** Cut from each frame, same atoms in the 9 frames of a channel:
  the Zn bonded to the donor water with its first shell (Zn-O < 2.47 Å for water,
  < 2.69 Å for urea O, Zn-Cl < 2.95 Å; the Q0a and exploratory cutoffs), the acceptor
  (E1 urea, E2 water, E3 Cl-; if it is bound to a Zn, as Cl 460 in E3, that Zn with its
  first shell, same cutoffs), and every whole molecule or ion with an atom within 3.0 Å
  of O_D, H or the acceptor atom (O_A; Cl in E3), chosen in the channel's δ = -0.7 frame.
  Charge = 2 n_Zn - n_Cl; singlet; non-periodic.
- **Periodic frame (descriptive).** The full 491-atom frame, E1 only.

### Levels
- Cluster: PBE-D3 with DZVP-MOLOPT-SR-GTH (the legacy label level) and with TZV2P-MOLOPT;
  revPBE-D3, BLYP-D3; PBE0-D3, revPBE0-D3, B3LYP-D3, each with full HFX and with ADMM
  (10 levels; r2SCAN-D3 dropped 2026-12-14). Reference: RI-MP2 with ccGRB-T (amended
  2026-12-29; was the ccGRB-T/ccGRB-Q two-point extrapolation), cross-checked with RPA@PBE
  at ccGRB-T.
- Periodic: PBE-D3 at the legacy label settings vs ADMM PBE0-D3 and ADMM revPBE0-D3;
  wall time per single point recorded.

### Settings (fixed 2026-12-14, owner's ok)
- Every cluster level: CUTOFF 800 Ry, REL_CUTOFF 60 Ry, margin 6 Å; PBE-D3/DZVP at the
  label settings, 650/65 Ry, margin 6 Å. Inputs from `src/partb/make_cluster_job.py` with
  `--margin 6` and `:800:60` (`:650:65` for DZVP) in each `--calc`; one cubic cell per
  channel.
- Every level with HFX (hybrids, full and ADMM; the HF of RI-MP2 and RPA): `&QS
  MIN_PAIR_LIST_RADIUS -1` (`pairlist=full` in each `--calc`). Amended 2026-12-17 (owner:
  "sim, pode gerar e submeter"): without it the HFX is truncated by the KS pair list in
  frames of large extent (hfx_energy_potential.F:587; journal 2026-12-16, 2026-12-17).
  E3 ADMM energies are not read until pB-T4 item (b) for E3 is settled.
  Settled 2026-12-24 by pB-T6 (owner ok): the item (b) range for E3 came from a wrong
  scaling (valence electrons); with a per-molecule additive offset, E3 lies 8.5 mHa from
  its prediction (limit 20 mHa; journal 2026-12-24). E3 ADMM energies are read.
- RI-MP2 and RPA: ERI_METHOD GPW, WFC_GPW at the CP2K defaults, AUTO_BASIS RI_AUX LARGE;
  RPA minimax quadrature, 12 points (all three are the generator's defaults).
- Basis (benchmarks on E1 δ = ±0.7, not registered yet; journal 2026-12-12, 2026-12-13):
  in pB-T2 (4624) every parameter at this base lies within 0.01 kcal/mol of its tightest
  tested value, in ΔE = E(+0.7) - E(-0.7); the pB-T2 PBE-D3/TZV2P ΔE at this base,
  7.8950 kcal/mol, is 0.005 from the pB-T2b (4625) tight reference (1000/80 Ry, margin
  10 Å), 7.9004.
- Not verified: E2 and E3 (their pB-T2b tight references failed: wavelet abort, int32
  overflow); RPA MGRID, margin and RI size. Accepted (owner): the
  largest convergence error seen, 0.21 kcal/mol (600/40 Ry, margin 4 Å, pB-T2b), is about
  a tenth of the tolerance. This replaces the "new test" outcome of the pB-T2b rule and
  the planned pB-T2c and pB-T2d.
- Run order: cheap to expensive. ccGRB-Q does not run in this CP2K build (4698; amendment
  2026-12-29).
  Wavelet solver limits (journal 2026-12-13) are not checked in advance: an abort shows in
  the first seconds of an input.

### Reading rule
- Per channel. Error per frame: e_i = ΔE_i(level) - ΔE_i(reference), kcal/mol; reference
  RI-MP2/ccGRB-T (amended 2026-12-29).
- A frame is "reference uncertain" if |ΔE_i(MP2) - ΔE_i(RPA)| > 1.0 kcal/mol, both at
  ccGRB-T (amended 2026-12-14); such frames are left out of the test. More than 3
  uncertain frames in a channel: that channel is inconclusive.
- A level is **adequate** for a channel if max |e_i| ≤ **2.0 kcal/mol** over its remaining
  frames (amended 2026-12-11; was 1.0). 2.0 kcal/mol ≈ 1.5 pK units at 300 K.
- Result: errors per level and channel, the adequate levels, and the cheapest of them.
  The labels are kept if the label level is adequate in all three channels; otherwise
  (not adequate or inconclusive in any channel) an ADR with the owner decides: relabel,
  correct (reweighting with a higher level) or report the error.
- Periodic layer: ΔE profiles and costs reported, no pass/fail.
- Specified 2026-12-29, before any production energy was read (owner: "ok, aplica o diff, commita
  e roda a leitura provisória").
  Uncertain frames are counted over the 8 frames other than δ = -0.70 (ΔE = 0 there).
  Which output counts: every input of the Part B production dirs, and of pB-T4a, T4b and
  T5 (production inputs), is a candidate for its point (channel, δ, level). Valid: PROGRAM
  ENDED, SCF converged, exit 0 and, for a level with HFX, no hfx_energy_potential.F:587
  warning (an output without `pairlist=full` counts if it has no warning; pB-T4 item (c)).
  Checked on every candidate, else the reading stops: CUTOFF/REL_CUTOFF as Settings, one
  cubic cell per channel, the same coordinates for each (channel, δ). Valid outputs of one
  point must agree within 1e-6 Ha. A point with no valid output, or with outputs that
  disagree, leaves that level without a verdict in that channel. 627.5094740631 kcal/mol
  per hartree.
- Cost, for "the cheapest": core-hours per single point (wall x MPI ranks x threads), mean
  over the 9 points of the channel. The hosts differ (n09-n11 AMD, n12 EPYC), so the ranking
  is approximate; the hosts are reported with it.
- Tool: `src/partb/read_partb.py`, tested in `src/partb/tests/` (agent, 2026-12-29).
- Claim: `docs/claims.md` ID-6 (pending; replaces ID-5, which replaced ID-4, which replaced
  ID-2).

### Limits
One pair and one Zn motif per channel, one composition; vertical energies on PBE-D3
geometries; MP2 is the top of what CP2K offers (no CCSD(T)); the MP2 reference is at
ccGRB-T, with no basis-set extrapolation, and its basis-set error is not estimated (amended
2026-12-29). The periodic layer covers E1 only. Numerical settings checked on E1 only
(Settings).

## Part C. Umbrella AIMD seeds for E1, E2, E3 (dataset generation)
Owner's ok, 2026-12-01: "Ok para umbrella no E1"; E2 and E3 "nos mesmos moldes" (ok, same
day). The windows are seeds for the new dataset; their free energies serve only Part D.
Jobs ask first.
- **Pairs** (0-based atom indices; CP2K uses 1-based). Chosen by fixed rules:
  - E1: the set-7 event (400 K): donor O 392, H 394, acceptor O 25 (urea not bound to Zn);
    Zn 457 is [ZnCl2(H2O)2].
  - E2: the H of a Zn-bound water with the shortest H...O to a free water over the five
    300 K runs: set-2 frame 2198, donor O 431, H 433, acceptor O 419 (H...O 1.36 Å).
  - E3: the same rule with Cl: set-3 frame 3425, donor O 440, H 441, acceptor Cl 460
    (bound to another Zn; H...Cl 1.68 Å).
- **CV.** δ = d(D-H) - d(A-H): `DISTANCE_FUNCTION`, `COEFFICIENT -1.0`, `INTERMOLECULAR`.
  Restraint K = 60 kcal/mol/Å^2 in CP2K's K(δ - δ0)^2 (k = 120 in the 1/2 k convention).
- **Windows.** δ0 = -0.7 to +0.9 Å every 0.1 Å (17 per channel). Start geometry: E1, the
  set-7 frame (production frames 2757-3956, δ from -0.75 to +0.74 Å) with δ nearest δ0;
  E2 and E3, in a chain: the window nearest the pair's δ starts from the chosen frame, and
  each next window (up and down in δ0) starts from the last frame of its neighbour.
  Velocities: Maxwell-Boltzmann at 300 K, fixed seed per window.
- **Dynamics.** PBE-D3 (DFTD3), DZVP-MOLOPT-SR-GTH, GTH-PBE, CUTOFF 400 Ry (owner,
  2026-12-01), REL_CUTOFF 40, EPS_SCF 1e-7, PS extrapolation, NVT Nosé (TIMECON 100 fs),
  0.5 fs, 300 K, 1500 steps (0.75 ps) per window; positions, forces and velocities every
  step. No stress tensor (NVT). 1500 steps (owner, 2026-12-01; was 1000): the test job 4436
  heated to ~340 K within 10 fs when started from a 400 K frame with 300 K velocities.
- **Layout.** 112 MPI x 1 thread on n12 (owner: multiples of 112; template: the owner's
  running AIMD jobs). Up to 4 windows at a time on the node.
- **Cost.** 24.0 s per step at 112 MPI x 1 (test job 4436, steps 2-20; the first step,
  from the atomic guess, took 205 s): 51 x 1500 steps ≈ 510 slot-hours of 112 cores
  (≈ 57,000 core-hours).
- **Checks.** `cp2k.psmp --check` on every input; δ(t) of each window computed from the
  positions; windows whose δ histograms do not overlap their neighbours (a gap, as defined
  in Part D) are reported.
- Run dirs: `runs/umbrella/v2/<E1|E2|E3>/w<δ0>/` (v1, 1000 steps, never submitted), made by
  `src/umbrella/make_windows.py`;
  commit recorded, clean tree.
- **E1 and E3 on n09-n11 (v3; owner, 2026-12-02).** `make_windows.py --host amd`: one MPI
  rank per physical core, 1 thread (64 on n09/n10, owner's layout there, job 4489:
  30.1 s/step vs 24.0 on n12; 48 on n11, as the owner's job 4358), one window per node,
  CP2K in parts of at most 10 h (WALLTIME 36000) restarted with EXT_RESTART. Inputs
  identical to v2 apart from WALLTIME and a restart dump every MD step (output only; CP2K
  writes none at a WALLTIME stop, test job 4491), checked by diff. Run dirs
  `runs/umbrella/v3/<E1|E3>/`;
  trajectory = part1/, part2/, ..., then the window dir; a step written twice keeps its
  later copy. Replaces the unstarted v2 jobs E3 4454-4470 and E1 4471-4487; E3 is
  submitted first (FIFO priority: its chain is the critical path). E2 stays on n12 (v2).
  On restart CP2K counts STEPS from the restart step (test job 4493), so each part asks
  for the remaining steps only.
- **Recovery on n12 (owner, 2026-12-04: "Redistribua os calculos parados na n12"; "ok pra
  tudo").** A NODE_FAIL of n09-n12 (2026-12-02 12:03:36) stopped E2 w-0.10 (4439, step
  826, restart at 800), E3 w-0.60 (4495, 537), E1 w-0.70 (4512, 526) and E1 w-0.60 (4513,
  492) and left the afterok chains E2 4440-4449 and E3 4496-4511 unsatisfiable.
  `src/umbrella/to_n12.py` (`48635f6`) writes `submit_n12.sh` in the window dirs: the n12
  layout above with the v3 parts loop; the restart step is read from STEP_START_VAL (v2
  dumps the restart every 100 steps), so E2 w-0.10 writes steps 801-826 twice (later copy
  kept; steps 801-803 agree within 2e-7 Ha). Inputs unchanged. Checked on copies of the
  real windows with a fake CP2K (resume, WALLTIME stops, chain, no progress, outputs
  without restart) and `cp2k.psmp --check` of the E2 part input. Cancelled 4440-4449,
  4496-4511 and the unstarted E1 4527-4528 (moved to n12); submitted 4546-4577
  (`runs/umbrella/submit_n12_2026-12-04.sh`; `v2/` and `v3/submitted.log`). E3 runs on n12.

## Part D. Are E2 and E3 minor relative to E1? (rule fixed 2026-12-01)
Owner's ok, 2026-12-01 ("4. Ok"). Uses the Part C windows; at PBE-D3, composition 16:49:17.
- **Quantity.** For each channel X, ΔG_X = -kT ln[P(δ > 0) / P(δ < 0)] at 300 K, from the
  unbiased δ distribution rebuilt by MBAR over its 17 windows; the first 250 fs of each
  window are discarded (amended 2026-12-01 with the owner's ok, before any window ran;
  was 100 fs; reason in Part C, Dynamics).
- **Error.** σ from block bootstrap: the remaining 500 fs of each window split in 5 blocks
  of 100 fs, 200 resamples.
- **Rule.** X is *minor* if ΔG_X - ΔG_E1 - 2σ > 3 kcal/mol (P ratio below ~1/150 at
  300 K; σ combined from both channels). X is *not minor* if ΔG_X - ΔG_E1 + 2σ < 3 kcal/mol.
  Otherwise inconclusive. A gap in window overlap makes that channel inconclusive: a gap is
  a pair of neighbouring windows whose δ histograms (t > 250 fs, bins of 0.01 Å) have an
  overlap coefficient Σ min(p, q) below 0.02 (amended 2026-12-07 with the owner's ok,
  before any δ was computed).
- **Limits.** One pair per channel, 0.5 ps windows, PBE-D3, one composition; for E2 the
  answer holds at 16:49:17 only (water-poor). Claim: `docs/claims.md` ID-3 (pending).
