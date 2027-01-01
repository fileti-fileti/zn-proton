# Umbrella-window frames labelled at the legacy level (dataset generation)

**Status (2026-12-09):** selection done in `runs/labels/umbrella-v1/` (960 frames, the 48
complete windows; E3 w+0.70 to +0.90 follow); T0 (4581) passed; T1-T3 running (4582-4584,
`runs/labels/umbrella-v1/jobs/`); no batch job yet. Decisions: ADR-0102 (owner,
2026-12-09). Dataset generation is exempt from the reading rule (ADR-0017). Every job needs
the owner's ok first.

## Selection
- **Windows.** The 51 Part C windows (`runs/umbrella/v2/E2`, `v3/E1`, `v3/E3`;
  `docs/phase0-event-audit.md`, Part C). A window enters only when it is complete (step
  1500). Trajectory: part1/, part2/, ..., then the window dir; a step written twice keeps
  its later copy.
- **Frames.** Steps 550, 600, ..., 1500 of each window, i.e. every 25 fs after 250 fs
  (owner, 2026-12-09). That gives 20 per window, 1,020 in all. The first 250 fs are left
  out: E1 starts hot (325-344 K), from set-7 frames that are already in the legacy dataset.
- **Why 25 fs.** Force autocorrelation C(Δt) = <F_i(t)·F_i(t+Δt)> / <|F_i|²>, averaged
  over the atoms of each element. Measured in E3 w+0.00 (t > 250 fs; agent, 2026-12-09,
  interactive, not registered):

  | Δt (fs) | 5 | 10 | 25 | 50 |
  |---|---|---|---|---|
  | C_F, H | -0.76 | 0.67 | -0.51 | 0.09 |
  | C_F, Zn | 0.87 | 0.63 | -0.01 | -0.38 |
  | C_F, Cl | 0.91 | 0.81 | 0.20 | -0.57 |
  | RMS displacement, heavy atoms (Å) | 0.033 | 0.062 | 0.130 | 0.225 |

  - The H forces oscillate with the O-H/N-H stretch (period about 10 fs) and stay
    correlated (|C| ~0.5) at 25 fs.
  - Zn and Cl decorrelate at about 25 fs.
  - Frames 10 fs apart therefore repeat most of their information. The window length
    (0.5 ps) limits the diversity more than the stride does.
  - If more frames are needed, take the intermediate steps (575, 625, ...) from the same
    trajectories.
- **Test split.** Whole windows δ0 = -0.40 and +0.40 of each channel: 6 windows, 120
  frames (owner, 2026-12-09). Fixed before any training. The δ ≈ 0 region stays in
  training; the MLMD-vs-AIMD free-energy comparison tests it.
- **Leakage check** (agent, 2026-12-09).
  - Method: the frame energies of `~/zinco-ml/reftraj/data/*/teste` matched against the
    legacy runs.
  - The legacy test runs are set-5 (300 K), set-8 (400 K) and set-10 (500 K).
  - The windows started from set-7 (E1), set-2 (E2) and set-3 (E3), all on the training
    side.
- **Tool.** `src/dataset/select_frames.py`, tested in `src/dataset/tests/`.
  - Output in `runs/labels/umbrella-v1/`:
    - `frames.xyz`, comment lines renumbered 1, 2, ... for CP2K REFTRAJ;
    - `COORD.xyz`;
    - `manifest.tsv`, one row per frame: channel, δ0, split, source step and file;
    - `selection.json`, with the commit and sha256 of the inputs and outputs.
  - Dry run on the 48 windows complete at 2026-12-09 (scratch dir, not kept):
    - 960 frames, 491 atoms, the same atom order in E1, E2 and E3;
    - 10 sampled frames identical to their source frames.

## Label level
- **Legacy input.** `~/zinco-ml/reftraj/300/set-1/REFTRAJ.inp`, identical in all ten sets
  (md5 checked):
  - PBE-D3 (DFTD3 pair potential, PBE reference), DZVP-MOLOPT-SR-GTH, GTH-PBE;
  - CUTOFF 650 / REL_CUTOFF 65 Ry, NGRIDS 4, EPS_DEFAULT 1e-12;
  - OT DIIS with FULL_KINETIC, EPS_SCF 1e-7, outer SCF 1e-6;
  - STRESS_TENSOR ANALYTICAL, cubic cell 17.8594 Å.
- **CP2K build.** The same as the legacy labels: 2024.1, compiled 2024-02-19 (`REFTRAJ.out`
  of set-1 and `UMB.out` of the windows); module `cp2k/2024.1-gcc-12.2.0-iy4ur5k`.
- **Data files.** Basis, potential and D3 files come from the module's data dir. The local
  `BASIS_MOLOPT` of sets 1-5 equals the module's (md5 4dbe2f2a29f0c43cfd909673a1a4c7e2).
- **Label input.** The legacy input with five lines changed: TRAJ_FILE_NAME,
  FIRST_SNAPSHOT, LAST_SNAPSHOT, STRIDE, STEPS. A test checks the diff. There is no
  restraint.
- **Tool.** `src/dataset/make_label_jobs.py`: one job dir per frame range, with
  REFTRAJ.inp, COORD.xyz, submit.sh and job.json (commit, sha256 of template and frames).

## Jobs
- **Layouts.** The owner's, as for the windows:
  - n12: 112 ranks x 1 thread; several jobs share the node.
  - n09-n11: whole node, one rank per physical core (64 on n09/n10, 48 on n11).
  - n09 kills CP2K after about 11-13 h (owner-reported). Jobs for n09-n11 are sized below
    about 6 h, from the measured time per frame.
- **Test jobs**, before the batch:
  - **T0 (n12).** Legacy set-1 snapshots 1001-1009, stride 2 (5 frames), compared with the
    legacy `REFTRAJ-1.ener` and `REFTRAJ-frc-1.xyz`. Passes if, for every frame,
    |ΔE| ≤ 1e-5 Ha and max |ΔF| ≤ 1e-4 Ha/bohr. Both limits are far below the model errors
    (1.8 meV/atom, 25 meV/Å). |ΔF| is the per-atom vector norm (agent, 2026-12-09, before
    T0 ended). Check: `src/dataset/check_t0.py`. Job dir `runs/labels/umbrella-v1/tests/T0`,
    apart from `jobs/`: these legacy frames are not new labels.
  - **T1 (n12), T2 (n10), T3 (n11).** Frames 1-20, 21-40 and 41-60: time per frame on each
    host. Their labels are production labels and are kept.
  - Checks on every job (`src/dataset/check_labels.py`; synthetic test in `src/dataset/tests/`):
    - frames labelled = frames asked;
    - positions written by CP2K = input frames;
    - no "SCF run NOT converged";
    - whether the stress tensor is printed. The legacy `REFTRAJ.out` has none (PRINT_LEVEL
      LOW, no &PRINT &STRESS_TENSOR): the legacy labels carry no virial, nor will these.
- **Batch.** The other frames, in ranges over n12 and n09-n11. E3 w+0.70 to +0.90 follow
  when the chain ends.
  - Plan (owner's ok, 2026-12-10; n10 and n11 down): 9 jobs of 100 frames, made at
    `45e2f6f`. n12 (`lab-n12`): 61-160 to 561-660, six jobs; n09 (`lab-n09`, 64 ranks):
    661-760, 761-860, 861-960. One label job at a time per node (`sbatch
    --dependency=singleton`): with T1 beside 4572 the E3 step went from 20.6 to 22.5 s
    (median), and the E3 chain is on the critical path. 100 frames keep an n09 job below
    ~6 h at the T2/T3 times (at most 185 s per frame).
  - Redistributed (owner's ok, 2026-12-10; n10 and n11 back at 06:00):
    - 06:17: 4594 (861-960) moved to n10 (`scontrol update`); 4589-4591 cancelled before
      they ran; 361-460 and 461-560 remade for n11, 561-660 for n10, at `87c68a8`.
    - 06:23 (owner: fill n12): 4588 and 4598 renamed `lab-n12b` and `lab-n12c`, so three
      label jobs run beside the E3 window (n12 full, 448 CPUs); 4593, 4596 and 4597
      cancelled before they ran; 361-460, 561-660 and 761-860 remade for n12 at
      `87c68a8` (4599-4601). n09, n10 and n11 keep 661-760, 861-960 and 461-560.
  - **SCF not converged** (owner's rule, 2026-12-10). CP2K 2024.1 aborts the job (no
    IGNORE_CONVERGENCE_FAILURE). A new job then runs from the failed frame k to the end
    of its range, so k starts from SCF_GUESS ATOMIC. If k fails again it is dropped and
    listed here with its channel and δ0, and the rest runs from k+1. The input stays the
    legacy one. Dropped frames are counted, because frames near the barrier may fail
    more often.
    - 4586 (61-160): frame 83 (E1 δ0 -0.30, step 650) not converged (OT stuck at
      gradient ~9e-7 for 100 inner steps); frames 61-82 kept. Rest: 4598 (83-160).
    - 4592 (661-760): frame 681 (E3 δ0 -0.70, step 550); 4598 (83-160): 143 (E1 +0.00,
      step 650); 4588 (261-360): 283 (E1 +0.70, 650); 4599 (361-460): 423 (E2 -0.30,
      650); 4594 (861-960): 923 (E3 +0.50, 650). Frames before each kept: 708 of 960.
    - Pattern (agent, 2026-12-10; not a result). Windows hold 20 frames from index
      1 mod 20, so step 650 is a window's third frame. Step-650 frames with an earlier
      window in the same job: 5 of 27 failed; in a job started in their window: 0 of 12.
      681 is the first frame after the E2 -> E3 change. The SCF guess is an ASPC
      extrapolation over the previous frames, so at step 650 it still uses the previous
      window.
  - **Reruns and new frames, one window per job** (owner's ok, 2026-12-10). Each job holds
    one window, or its rest from a failed frame, and starts from SCF_GUESS ATOMIC; input
    unchanged. A failed frame is rerun from it to the end of its window; if it fails
    again, it is dropped and listed (rule above).
    - v1, 252 frames, 13 jobs: 143-160, 283-300, 301-320, 321-340, 341-360, 423-440,
      441-460, 681-700, 701-720, 721-740, 741-760, 923-940, 941-960.
    - E3 w+0.70 to +0.90 (complete 2026-12-10): `runs/labels/umbrella-v1b/`, same tool,
      steps and test split; 60 frames (E3, all train); 3 jobs.
    - Hosts: n12 four chains (`lab-n12a`-`d`, 10 jobs); n09, n10, n11 one chain each
      (2 jobs each); `--dependency=singleton`.
  - Ranges overlap after a rerun: the labels of a frame come from the job that converged
    it.
- **Cost estimate** (floor, not a result). The legacy labels took 16.8 s per single point
  on 448 cores, about 2.1 core-h per frame. That gives at least about 2,100 core-h for
  1,020 frames. The real number comes from T1-T3.

## Output, for SDumont
- **Per frame:** energy, forces, `config_type` (umbrella_E1/E2/E3), source window and
  step, split. Written as extxyz, with the manifest and sha256. Sets of
  `select_legacy_extra.py`: `config_type` legacy_300K/400K/500K, run, AIMD snapshot and time.
- **Tool.** `src/dataset/export_labels.py`, tested in `src/dataset/tests/` (agent,
  2026-12-29). Rebuilds the frame -> job map and requires it to equal `label_map.tsv`;
  checks selection sha256, .out vs .ener energy (1e-8 Ha), one cell and one element order.
  Writes `train.xyz`, `test.xyz` (ASE extxyz), `manifest.tsv`, `export.json`,
  `sha256sums.txt`. eV and eV/Å with the legacy constants (27.211386, 51.422067);
  keys `energy`/`forces`, as the legacy MACE files; their constants differ slightly
  (`docs/legacy-dataset.md`, Checked on SDumont).
  Dry run 2026-12-29 (scratch, not kept): 1020 frames pass; ASE 3.28 reads 900 + 120;
  27 sampled frames equal the CP2K files within 5e-11 (eV, eV/Å), positions exact.
- **Merge.** On neumann, by `src/dataset/build_dataset.py` (owner's ok, 2026-12-30; changes ADR-0102
  item 5, which had it on SDumont). Current: `runs/labels/export-v2` (1430 frames) and
  `runs/dataset/v2` (2027-01-01).
- **Copy path:** neumann → laptop → SDumont.
- **Validation of the trained model.** DFT on MLMD frames: yes (owner, 2026-12-31;
  `docs/training-protocol.md`, decision 7). Number of frames and criterion: in the MLMD protocol,
  fixed before its data.
