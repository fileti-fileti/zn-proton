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

## Open points (agent, 2026-11-30)
Each matters for phase 0 or for any new training; none is checked yet.
1. **Mapping.** Which directories hold the ten runs, the 650 Ry labels and the test runs?
   What are `reftraj_dipole/` (labels with dipoles for MACE-LES?) and `full-trajectories/`?
   TODO(owner).
2. **Composition.** One 1:3:1 formula unit has 30 atoms (ZnCl2 3, three urea 24, water 3);
   491 is not a multiple of 30. TODO(owner): the actual numbers of ZnCl2, urea and water
   in the 491-atom cell.
3. **Frame correlation.** ~1,000 frames from 5 ps of production is a stride of ~5 fs. The
   random 90/10 split then puts near-duplicates of training frames in validation. The
   train/validation agreement therefore does not test overfitting; the held-out test runs do.
4. **500 K.** With two runs at 500 K and one held out for testing, the 500 K training
   frames come from a single 6 ps run.
5. **Weights vs rare events.** The 1.0 / 0.8 / 0.3 weights lower the hot frames, which are
   the likeliest to hold proton transfers. Any reactive data need their own weight.
6. **Proton transfer in the labels.** Unknown whether any labelled frame holds a
   transferred proton (phase 0, dataset audit). Urea releases HNCO above 425 K (Schaber 2004),
   so the 500 K frames may also hold urea decomposition chemistry.
7. **Stage two.** If training used `--swa`/`--stage_two`, MACE's default stage-two weights
   (energy 1000, forces 100 on the current `main`) override the stated 1:10 ratio for the
   last ~25 % of epochs. TODO(owner): was it on, and with which weights?
8. **Mismatch in counts.** "~50,000 generated, ~10,000 selected" (Figure S1) vs "~1,000
   frames per run" (S1.1): check which count the raw directories hold.
