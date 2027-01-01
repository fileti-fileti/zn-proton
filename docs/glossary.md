# Glossary

One line per term.

- **ADR**: Architecture Decision Record, `docs/decisions/NNNN-*.md`; never edited once accepted, only superseded.
- **Bare repo**: a git repo with no working tree; `origin` of the neumann repos created before ADR-0012.
- **Claim**: a statement in `docs/claims.md` with a reading rule fixed before the result.
- **Deploy key**: an ssh key with access to one GitHub repo only; one per (repo, machine) (ADR-0012).
- **Ledger**: `results/cost_ledger_<machine>.csv`, one row per ended job.
- **Reading rule**: method (quantity, analysis parameters, error) and, for a comparison, when
  a difference counts (yes/no/inconclusive), fixed before the output is analysed (ADR-0017).
- **Registered result**: verbatim copy under `results/<name>/` with `PROVENANCE.json` checksums.
- **Status block**: the part of `CLAUDE.md` between the STATUS markers; current state only.
- **Teach-back**: the owner explains a research decision in their own words before it is
  adopted. Dropped by ADR-0017.
- **ASPC (SCF guess)**: CP2K wavefunction extrapolation over the previous frames, used by the
  legacy label input (`REFTRAJ.out`: "Extrapolation method: ASPC"); why label jobs hold one window.
- **delta (proton-transfer coordinate)**: d(O_D-H) - d(O_A-H); negative on the donor side,
  zero at the midpoint, positive on the acceptor side.
- **E1–E4**: phase-0 proton-transfer channels from Zn-OH2: E1 to a urea O not bound to Zn,
  E2 to water, E3 to Cl-, E4 relay onward (`docs/phase0-event-audit.md`).
- **Gap (window overlap)**: two neighbouring umbrella windows whose δ histograms (t > 250 fs,
  0.01 Å bins) have OVL < 0.02; makes a Part D channel inconclusive.
- **Host (of an H)**: its nearest heavy atom (O, N, Cl, Zn, C; minimum image); a lasting
  host change is a Q0a event.
- **Label chain (`lab-<node>`)**: Slurm job name shared by label jobs that run one after
  another (`sbatch --dependency=singleton`); n12 runs three (`lab-n12`, `lab-n12b`,
  `lab-n12c`) beside the E3 window.
- **Label level**: the DFT settings of the training labels; here the legacy one: PBE-D3,
  DZVP-MOLOPT-SR-GTH, GTH-PBE, 650/65 Ry (ADR-0102).
- **Leakage (train/test)**: test frames correlated with training frames (same run or
  window), which makes the test error look smaller than it is.
- **Neutral defect cell**: a cell kept neutral that holds an excess proton (+1 HCl), a
  Zn-OH (-1 HCl: Zn(OH)Cl in place of ZnCl2 + H2O), or both defects as an ion pair.
- **Olation**: two Zn-OH groups bridging into Zn-OH-Zn; a step toward zinc hydroxide
  chlorides such as simonkolleite.
- **OVL (overlap coefficient)**: Σ min(p, q) over the common bins of two normalised
  histograms; 1 = identical, 0 = disjoint.
- **Part (of a window)**: one CP2K run inside an umbrella window job (v3 `submit.sh` on
  n09-n11, `submit_n12.sh` on n12), ended by WALLTIME (10 h, v3 inputs) or by a failure;
  its outputs move to part<N>/ and the next part restarts it from UMB-1.restart.
- **Phase 0**: the first stage of this project (owner, 2026-12-01): audit of the legacy
  AIMD for proton transfers, and cluster benchmark of the label level. Until 2026-12-01 it
  meant testing the transfer seen in the published model's MLMD.
- **Q0a**: phase 0 Part A, the proton-transfer audit of the 10 legacy AIMD runs (claim ID-1).
- **REFTRAJ**: CP2K MD ensemble that computes energy and forces on the frames of a given
  trajectory, by position in the file (FIRST_SNAPSHOT..LAST_SNAPSHOT); used for labels.
- **T0-T3**: test jobs before the label batch (`docs/dataset-umbrella-labels.md`, Jobs). T0
  recomputes 5 legacy set-1 frames and checks them against the legacy labels; T1 (n12),
  T2 (n10), T3 (n11) label frames 1-20, 21-40, 41-60 of `umbrella-v1` to measure the time
  per frame on each host, and their labels are kept.
- **Umbrella window**: AIMD run restrained at δ0 by K(δ - δ0)^2; 17 per channel in Part C.
- **umbrella-v1, umbrella-v1b**: label frame selections under `runs/labels/`: v1, 960 frames of
  the 48 windows complete on 2026-12-09; v1b, 60 frames of E3 w+0.70 to +0.90.
- **Uronium**: protonated urea, [H2N-C(OH)-NH2]+, protonated on the carbonyl O.
- **ZU-8**: the hydrated eutectic ZnCl2:urea:H2O 1:3:8 of the scout report (Chem. Eng. J.
  493, 152526, 2024); the ratio is still to be confirmed.
- **ADMM**: auxiliary density matrix method; CP2K computes the HF exchange in a small
  auxiliary basis (admm-*) plus a GGA exchange correction; Part B runs hybrids with and without it.
- **ccGRB-T/Q**: triple- and quadruple-zeta Gaussian basis sets for GTH pseudopotentials
  (`BASIS_ccGRB_UZH`); the Part B MP2 and RPA reference, at ccGRB-T only (the T -> Q
  extrapolation was dropped 2026-12-29: ccGRB-Q does not run in this CP2K build).
- **Label map**: `runs/labels/<set>/label_map.tsv` (`src/dataset/label_map.py`): for each frame,
  the job dir and output row whose labels count (the job that converged it).
- **Part B cluster**: the non-periodic cut of one channel, same atoms in its 9 frames
  (`analysis/phase0/partb_clusters.py`, `runs/phase0/partB/clusters/`).
- **pB-T<n>**: Part B test jobs (`runs/phase0/partB/tests/T<n>`); not the label tests T0-T3.
- **ERI_METHOD GPW / OS**: how CP2K computes the RI integrals of MP2 and RPA: GPW (on a plane-wave
  grid, own WFC_GPW cutoff) or OS (analytic Obara-Saika). OS gives broken RI-MP2 energies in the
  neumann build (journal 2026-12-12); Part B uses GPW. pB-T1d: the 2026-12-12 diagnostic of this.
- **AUTO_BASIS RI_AUX SMALL / MEDIUM / LARGE**: the RI auxiliary basis of MP2 and RPA that CP2K
  generates from the orbital basis; Part B uses LARGE until pB-T2 fixes the size.
- **Cluster margin**: vacuum per side of the cubic cluster cell in Part B (Å, `--margin` or
  `margin=` in `make_cluster_job.py`); edge = largest extent over the channel's frames + 2 x margin.
- **Tight reference (pB-T2b)**: one setting tighter than every value tested in pB-T2 (PBE-D3/TZV2P:
  CUTOFF 1000, REL_CUTOFF 80, margin 10 Å); the per-parameter choices are checked against it together.
- **Wavelet grid limits**: CP2K free-BC wavelet solver, cubic grid of n points: abort if 2n is not
  a `fourier_dim` length at high rank counts; silent wrong Hartree energy if n1·n2·n3 > 2^31 - 1.
- **Host amd**: `--host amd` of `make_label_jobs.py` and `make_cluster_job.py`: batch nodes (n10, n11;
  labels also n09), whole node, one MPI rank per physical core (64 on n09/n10, 48 on n11), `taskset`
  pinning; `make_cluster_job.py` allows only GGA and ADMM levels there (memory).
- **Part B settings**: CUTOFF 800 / REL_CUTOFF 60 Ry and margin 6 Å for every cluster level (DZVP
  650/65), RI_AUX LARGE, WFC_GPW defaults, RPA quadrature 12; `docs/phase0-event-audit.md`, Part B.
- **Outer SCF (legacy input)**: `&OUTER_SCF` with no outer variables: CP2K restarts the 100-step
  inner loop only while the gradient is above the outer EPS_SCF (1e-6); an inner loop that ends
  between 1e-7 and 1e-6 aborts ("SCF run NOT converged"). `maxscf=` raises the inner limit.
- **Restart guess (Part B)**: `restart=<wfn>` of `make_cluster_job.py`: SCF_GUESS RESTART from a
  converged wavefunction of the same atoms and orbital basis, copied as `guess_*.wfn`; for the E3
  hybrids, which diverge from SCF_GUESS ATOMIC (4646; test pB-T3).
- **Pair-list truncation (HFX)**: CP2K evaluates HFX only on the KS sparsity pattern of the
  overlap pair list; for cluster frames of large extent part of the exchange is dropped
  (WARNING hfx_energy_potential.F:587, "KS matrix is not 100% occupied") and the energy is not
  variational. `pairlist=full` of `make_cluster_job.py` sets `&QS MIN_PAIR_LIST_RADIUS -1`.
- **Hybrid offset (Part B)**: E(hybrid-ADMM) - E(PBE-D3/TZV2P) of the same frame, in Ha; a
  check of the hybrid total energies (pB-T4 item b), scaled between clusters per molecule
  (pB-T6: o(E3) = 2 o(E1) - 4 w, w the offset of one water), not per valence electron.
- **Reference uncertain (Part B)**: a frame whose |ΔE(RI-MP2) - ΔE(RPA@PBE)|, both at
  ccGRB-T, exceeds 1.0 kcal/mol; left out of the test; more than 3 of the 8 frames of a
  channel make it inconclusive.
- **Valid output (Part B reading)**: a candidate output that ended, converged its SCF, exited
  0 and, for a level with HFX, has no hfx:587 warning (`src/partb/read_partb.py`).
- **Label export**: `src/dataset/export_labels.py`; label sets to `train.xyz`, `test.xyz`
  (ASE extxyz), `manifest.tsv`, `export.json`, `sha256sums.txt`.
- **Dataset v1**: `runs/dataset/v1/`, by `src/dataset/build_dataset.py`; legacy labels plus
  `export-v1`, split into train and test by whole AIMD runs and whole umbrella windows.
- **legacy-extra-v1**: `runs/labels/legacy-extra-v1/`; frames of the legacy training runs from
  2 to 3 ps, which the legacy labels do not cover, labelled at the legacy level.
- **Atom reference (E0)**: energy of the isolated atom at the label level
  (`src/dataset/make_atom_refs.py`); MACE subtracts the E0s from the total energy.
- **legacy-extra-test-v1**: `runs/labels/legacy-extra-test-v1/`; as legacy-extra-v1, for the
  held-out test runs (sets 5, 8, 10): 123 frames.
- **Dataset v2**: `runs/dataset/v2/`, by `build_dataset.py` from `runs/labels/export-v2` (umbrella
  and both legacy-extra sets) plus the legacy labels; 3987 train, 843 test.
- **Label offset**: energy of the label (650/65 Ry) minus energy of the MD on the same frame; about
  0.020 Ha per cell for PBE-D3 MD at 400/40 Ry (`docs/legacy-dataset.md`, Checked on neumann).
- **Naive fine-tuning**: MACE training restarted from a foundation model on the new data only, one
  head (`--multiheads_finetuning=False`; the default is True).
- **δ-force bias (b)**: mean over a test window of the model's error in the force on H along δ
  (`docs/training-protocol.md`, Reading rule).
- **E0 shift (c)**: the constant per atom added to the six atom references so that the fine-tuning
  starts with zero mean energy error on the training frames (`src/train/shift_e0s.py`).
- **Starting error**: energy and force RMSE on valid.xyz before the first training step; MACE prints
  it in its `Initial:` log line, and `shift_e0s.py` predicts it. Equal values: right E0s and model.
- **Foundation evaluation**: energies and forces of the unchanged foundation model on train.xyz and
  valid.xyz (`make_train_job.py eval`, `runs/train/v1/foundation-eval`); the input of `shift_e0s.py`.
- **Timing job**: the seed-1 training stopped after one epoch (`make_train_job.py train --epochs 1`);
  gives the time per epoch, the memory and the `Initial:` line. A benchmark: supports no claim.
