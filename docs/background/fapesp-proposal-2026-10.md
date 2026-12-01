# Funding proposal (FAPESP Regular, revised, October 2026): what this project takes from it

Source: `projeto-FAPESP-2026-revisado.pdf`, 24 pages, supplied by the owner on 2026-12-01;
copy in `data/background/` (not in git). The process number is not written here.
TODO(owner): grant status (submitted, approved) and start date.

## Scope and fit
- Three axes: (1) an MLFF for ZnCl2+urea+water; (2) DMIm-FSI eutectics with H+, Li+, Na+,
  K+; (3) ChCl:urea / Prussian Blue interfaces. Only axis 1 bears on this repo.
- **Objective 1 as written.** One MLFF transferable over the whole composition range,
  "from dilute aqueous media to anhydrous DEEs and their progressively hydrated forms".
  The focus is coordination, polarization and ion transport; the high charge density and
  polarizability of Zn2+ is named as the hard test.
- **Fit (agent's reading).** The proposal names neither proton transfer nor hydrolysis.
  The zn-proton question (owner, 2026-11-30) is a new direction inside axis 1. Its
  composition range (1:3:0 to 1:3:8, 30 m aqueous ZnCl2 as anchor) sits inside the
  proposal's range.

## Methods stated
- **Data.** DFT reference data from AIMD at several temperatures and compositions, from
  isolated species to concentrated and hydrated phases; iterative active learning
  (DP-GEN) to add high-uncertainty configurations.
- **Model.** Objective 1 says the potential "will be built with DeePMD", with hybrid
  models or long-range corrections (DPLR, ref. 31) as needed. The MLMD section names both
  DeePMD-kit and MACE (fine-tuning MACE-MP-0). The published model is a fine-tuned MACE
  (`docs/legacy-dataset.md`). The architecture for zn-proton is not decided; it needs an
  ADR after phase 0.
- **AIMD.** CP2K, GGA-PBE, GTH pseudopotentials, NVT, Nosé–Hoover. Analysis with TRAVIS,
  including bond formation and breaking; see the TRAVIS caveat in
  `proton-qa-2026-11.md` (second reading).
- **A statement, not a result.** The proposal says a trained MLFF keeps "a precision
  virtually identical to AIMD, including bond breaking and formation". For proton
  transfer in this system that is the open question of phase 0.

## Experiments and people for Objective 1
- **Experimental partner:** João A. P. Coutinho (CICECO-Aveiro).
- **Techniques listed:** FTIR, Raman, NMR, SAXS; TGA (stability, decomposition), DSC;
  viscosity, density; EIS (conductivity), CV, coin cells. Timeline for the ZnCl2 DEE:
  EIS, Raman and NMR in semesters S3–S4.
- **Not planned:** acidity (H0, indicator) or pH. TODO(owner): can the collaboration
  measure it? A TGA of the 1:3:1 liquid would answer `docs/legacy-dataset.md`, point 9.
- **MLFF development:** André Ponce de Leon and Davi Fileti (ICMC-USP). Simulation,
  analysis and writing: Guilherme Colherinhas (UFG). The other members work on axes 2–3.

## Commitments that bind this repo
- **Data deposit.** Training data and MLMD trajectories "will be deposited a priori in
  public repositories (NOMAD, Materials Cloud, Zenodo), for immediate availability, not
  on request". The repo rule today: private repo, data on the owner's machines
  (`CLAUDE.md`). TODO(owner): when to deposit (at publication?); an ADR when the first
  dataset is ready.
- **Timeline.** 36 months in six semesters. ZnCl2 DEE: CMD and AIMD S1–S2, MLFF training
  S2–S4, integrated analysis S2–S4. A 12-month postdoc (BCO) from year 2 for MLMD
  production.
- **Computing.** "Dedicated computing infrastructure acquired within this project".
  TODO(owner): which and when (the scout assumed one RTX PRO 4500 Blackwell node).

## Zn-related references cited (not yet checked)
Check each against Crossref before it enters `docs/references.bib`; none has been read for
proton-transfer or acidity content.
- #20 Olowookere & Turner, J. Phys. Chem. B 129, 10407 (2025): MLIPs for aqueous metal
  salts.
- #23 Wang, Deng & Yan, ACS Appl. Energy Mater. 6, 10585 (2023): water-in-DES
  electrolyte for Zn-ion hybrid supercapacitors.
- #26 Zhao et al., ACS Nano 19, 35237 (2025): Zn salts in electrolyte design.
- #27 Chen et al., J. Energy Chem. 101, 570 (2025): Zn||organic batteries in a hydrated
  deep eutectic solution.
- #36 Zhao et al., Nano Energy 57, 625 (2019): water-in-DES electrolytes for Zn anodes.
- #29 DP-GEN (Zhang et al., Comput. Phys. Commun. 253, 107206, 2020); #31 DPLR (Zhang et
  al., J. Chem. Phys. 156, 2022).

## Checks of the text (agent, 2026-12-01)
- Duplicate references: #8 = #25 and #24 = #28.
- #49 (MACE) has a garbled author list; its initials fit Batatia, Kovács, Simm, Ortner and
  Csányi. Check before reuse.
- Team section typos: "Vladslav" (vs "Vladislav"), "IF-URFGS", "UFGO".
