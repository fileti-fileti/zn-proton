# Legacy dataset and model (ZnCl2:urea:H2O 1:3:1)

Source: the SI text of the accepted MLMD paper (sections S1.1–S1.4 and S2.1), pasted by the
owner on 2026-11-30. Everything below "As written in the SI" is the SI's statement, not a
project result; a number used for a claim must first be registered (ADR-0008, ADR-0101).
Data on neumann: `~/zinco-dados-brutos`, `~/zinco-ml` (ADR-0101).

## As written in the SI
- **AIMD sampling (S1.1).** CP2K/Quickstep, PBE-D3, GTH pseudopotentials,
  DZVP-MOLOPT-SR-GTH, cutoff 350 Ry, relative cutoff 40 Ry, EPS_SCF 1e-6, NVT. Ten runs of
  6 ps (1 ps equilibration + 5 ps production) from distinct GROMACS starts: five at 300 K,
  three at 400 K, two at 500 K. The SI states that the electrolyte is above its thermal
  stability range at the higher temperatures, which were used for sampling only. About
  1,000 frames per run extracted with REFTRAJ: ~10,000 raw frames (~5,000 / ~3,000 /
  ~2,000 at 300 / 400 / 500 K).
- **Labels (S1.2).** Single points at PBE-D3 with a 650 Ry cutoff. Training frames by
  uniform stride per temperature: ~2,800 (1,300 / 1,000 / 500). Test set: 600 frames (200
  per temperature) from held-out runs, one run per temperature. Config weights 1.0 / 0.8 /
  0.3 for 300 / 400 / 500 K. Train/validation split 90/10 (~2,500 / ~270), random after
  shuffling. Figure S1 caption: ~50,000 configurations generated, ~10,000 selected.
- **Training (S1.3).** Fine-tuned from MACE-MP-0 small with the aMACEing toolkit;
  architecture inherited (2 message-passing layers, correlation order 3, spherical
  harmonics up to l = 3, 522,394 parameters), radial cutoff 6.0 Å; Adam, learning rate
  0.01, gradient clipping 10.0; loss weights energy 1.0, forces 10.0; 200 epochs on a
  V100, float64. Reported force RMSE 24.9 / 25.3 meV/Å (train/validation), energy RMSE
  1.8 meV/atom.
- **MLMD (S1.4).** LAMMPS with `pair_style mace` (ACEsuit fork), 1 fs, 3D PBC. Boxes:
  491 atoms (17.9 Å), 982 (22.6 Å), 1964 (28.5 Å); production in the 982-atom box. CG
  minimisation, 50 ps NVT equilibration (Nosé–Hoover, 0.1 ps), 1 ns NVT production at 300,
  325, 350, 375 and 400 K, frames every 50 fs, momentum zeroed every 1,000 steps. Analysis
  with TRAVIS (RDFs, coordination), MSD diffusion, Arrhenius fits.
- **Test set (S2.1).** Energy RMSE 1.9 meV/atom, force RMSE 31 meV/Å on the 600 test frames.

## Checked in the files (agent, 2026-12-01; `~/zinco-ml/reftraj/`, read-only)
- **AIMD cell.** All 10 runs (300/set-1..5, 400/set-6..8, 500/set-9..10), first frame of
  `PRODUCTION-pos-1.xyz`: 491 atoms, Zn16 Cl32 C49 N98 O66 H230, i.e. 16 ZnCl2 + 49 urea
  + 17 H2O (1 : 3.06 : 1.06); cubic cell 17.8594 Å (`REFTRAJ.inp`).
- **Starts (owner, 2026-12-01).** Each of the 10 runs starts from a different frame of
  one long classical MD run: same size and composition, decorrelated starts.
- **AIMD input.** PBE-D3 (DFTD3 pair potential), NVT Nosé (TIMECON 100 fs), timestep 0.5 fs;
  functional and cutoff: Checked on neumann, below. Set-1 ran with 448 MPI x 1 thread on n12;
  14.8 s per MD step (mean of the time column of `PRODUCTION-1.ener`). Corrected 2027-01-01:
  the 350/40 Ry and EPS_SCF 1e-6 given here came from a file of another system.
- **Label input (300/set-1, `REFTRAJ.inp`).** PBE-D3, 650/65 Ry (the SI gives no relative
  cutoff for the labels), EPS_SCF 1e-7 (outer 1e-6), snapshots 1001–5999 of
  `PRODUCTION-pos-1.xyz` with stride 2. Job `script-epyc`: 224 MPI x 2 threads on n12;
  16.8 s per single point (mean over the 978 evaluations in `REFTRAJ-1.ener`).
- **Not yet understood.** The set-1 label job (slurm 2954) ended with an MPI rank killed
  (signal 9) after 978 evaluations; `PRODUCTION-1.ener` has 5034 rows and ends at
  3000.0 fs. Which frames entered training and test stays open (points 1 and 8).

## Checked on SDumont (agent, 2027-01-01, read-only)
Paths relative to `/scratch/acmes/eudes.fileti3/projects/zncl2/`.
- **Model and MLMD.** `mace_sr/training/zncl2_lammps_f64.model` is the model loaded by the
  production inputs in `mace_sr/md/production/` (300K to 400K, medium). `PROJETO.md` gives its
  source as `zncl2_epoch127.model`.
- **Training.** Job 11486370 (`shared/logs/mace-zn-full-11486370.out`) has the SI's settings and
  522,394 parameters. Batch 4; validation: a random 10 % (273 of 2737 frames). The log ends at
  epoch 186, not 200. Starting energy RMSE 4.63 eV/atom: the E0s did not match the foundation.
- **Counts.** `shared/data/processed/train.xyz` 2737 frames (1301 / 969 / 467 at 300 / 400 /
  500 K), `test.xyz` 576 (195 / 192 / 189); the SI says ~2,800 and 600. Total 3313.
- **Units.** `shared/scripts/build_dataset.py` uses 27.2114 eV and 0.529177 Å; this project uses
  27.211386 eV and 51.422067 eV/Å. Energies differ by a constant 0.11 meV/atom, forces by 1e-6
  (relative). Never mix these xyz files with our datasets.
- **Functional.** `PROJETO.md` says the AIMD functional was BLYP-D3. It was PBE-D3 (next section).

## Checked on neumann (agent, 2027-01-01, read-only)
- **Stray input.** `300/set-1/PRODUCTION.inp` and `EQUIL.inp` (in `~/zinco-dados-brutos` and
  `~/zinco-ml/reftraj`) belong to another system: BLYP-D3, kinds C H O N S F Na, cell 19.46 Å,
  350/40 Ry, EPS_SCF 1e-6. Only set-4 and set-10 keep the input of their AIMD (last restart):
  PBE-D3, 400/40 Ry, EPS_SCF 1e-7. The `.out` files do not print the functional or the cutoff.
- **Functional: PBE-D3 in the ten runs.** Energy of the PBE-D3 label (650/65 Ry) minus energy of
  the AIMD on the same frame, 934-980 frames per run: means of 0.0196 to 0.0214 Ha per cell,
  standard deviation 0.0012-0.0014 Ha within a run. Another functional would not give one small
  constant.
- **Cutoff: 400/40 Ry fits, 350/40 Ry is not excluded.** The 51 umbrella windows (400/40 Ry, same
  labels) give means of 0.0194 to 0.0210 Ha once the restraint energy, which their `.out` includes,
  is removed. No run at 350 Ry was compared. The SI gives the values of the stray input (350/40 Ry,
  1e-6). TODO(owner): which cutoff did the ten runs use, and does the SI need a correction?
- **Effect here: none on the labels**, all at 650/65 Ry (ten identical `REFTRAJ.inp`).

## Open points (agent, 2026-11-30)
Each matters for phase 0 or for any new training; none is checked yet.
1. **Mapping.** Which directories hold the ten runs, the 650 Ry labels and the test runs?
   What are `reftraj_dipole/` (labels with dipoles for MACE-LES?) and `full-trajectories/`?
   TODO(owner). Partly answered 2027-01-01: runs and labels in `<T>/set-<n>/`, test runs 5, 8 and
   10; `full-trajectories/` has PBE-D3 inputs at 650/65 Ry for the ten runs, but a trajectory only
   for 300/set-1 (97 frames, to 298.5 fs).
2. **Composition.** One 1:3:1 formula unit has 30 atoms (ZnCl2 3, three urea 24, water 3);
   491 is not a multiple of 30. TODO(owner): the actual numbers of ZnCl2, urea and water
   in the 491-atom cell. Answered for the AIMD cell: 16:49:17 (section above).
   Stronger (agent's arithmetic, 2026-12-01): ZnCl2 and H2O add multiples of 3 atoms and
   491 ≡ 2 (mod 3), so the urea count n_u obeys 8 n_u ≡ 2 (mod 3), i.e. n_u ≡ 1 (mod 3).
   n_u is then not a multiple of 3: the cell cannot hold exactly 3 urea per ZnCl2, whatever
   the water count, so it is not exactly 1:3:1 (16:49:17 and 17:49:16 both give 491).
   The same holds for the 982-atom box, where the production
   MLMD ran (n_u ≡ 2 mod 3), and for the 1964-atom box (n_u ≡ 1 mod 3). These two were
   built separately with 2x and 4x the atoms of the small one, not replicated (owner,
   2026-12-01); their edges fit the same number density: 17.9 Å x 2^(1/3) = 22.6 Å,
   x 4^(1/3) = 28.4 Å (SI: 28.5). TODO(owner): the same counts for those two boxes.
3. **Frame correlation.** ~1,000 frames from 5 ps of production is a stride of ~5 fs. The
   random 90/10 split then puts near-duplicates of training frames in validation. The
   train/validation agreement therefore does not test overfitting; the held-out test runs do.
   Checked 2026-12-30: the labels are 1 fs apart and cover about 1 ps per run (1000.5 to
   1934-1980 fs), not 5 ps. `legacy-extra-v1` and `legacy-extra-test-v1` add 2-3 ps.
4. **500 K.** With two runs at 500 K and one held out for testing, the 500 K training
   frames come from a single 6 ps run.
5. **Weights vs rare events.** The 1.0 / 0.8 / 0.3 weights lower the hot frames, which are
   the likeliest to hold proton transfers. Any reactive data need their own weight.
6. **Proton transfer in the labels.** Unknown whether any labelled frame holds a
   transferred proton (phase 0, dataset audit). Urea releases HNCO above 425 K (Schaber 2004),
   so the 500 K frames may also hold urea decomposition chemistry.
7. **Stage two.** If training used `--swa`/`--stage_two`, MACE's default stage-two weights
   (energy 1000, forces 100 on the current `main`) override the stated 1:10 ratio for the
   last ~25 % of epochs. Answered 2027-01-01: off (no such key in `config_finetune.yaml`, no
   stage two in the log of 11486370).
8. **Mismatch in counts.** "~50,000 generated, ~10,000 selected" (Figure S1) vs "~1,000
   frames per run" (S1.1): check which count the raw directories hold.
   The scout report (Oct 2026) gives 3,313 labelled frames for this campaign; the SI
   gives ~2,800 training + 600 test. TODO(owner): which count the label dirs hold.
   The 3,313 are the published train and test files (2737 + 576, Checked on SDumont).
   Answered 2027-01-01: the label dirs hold 9,648 labelled frames, 934-980 per run.
9. **Thermal stability at 400 K.** S1.1 says the elevated AIMD temperatures (read as 400
   and 500 K) lie above the electrolyte's estimated thermal stability range; S1.4 calls
   300–400 K "the physically accessible liquid range". The two disagree at 400 K, where
   the MLMD ran. The first answer (`docs/background/proton-qa-2026-11.md`) mentions a
   reviewer's question on TGA mass loss at 400 K. TODO(owner): the measured stability
   limit (TGA, if any) and what the reviewer asked. Phase 0 needs it if events appear
   only at the higher temperatures.
