# Proton transfer in ZnCl2:urea:H2O: the owner's questions, the first answer, corrections

Source: "MLMD-only Liquid Electrolyte Scout (Oct 2026) - COMPLEMENTO", PDF supplied by the
owner on 2026-11-30 (copy in `data/background/`): the owner's questions, the SI text of
the accepted paper (summarised in `docs/legacy-dataset.md`) and an agent's answer.
Corrections come from the literature review of 2026-11-30. Nothing here is a project
result.

## The owner's questions (translated)
1. How can the dataset include the rare proton-transfer events with their due weight?
2. How should these transfers be treated?
3. Could a constrained transition-state simulation generate trajectories that contain
   them, for selection into the dataset?
4. One temperature only?
5. Does only water transfer protons, or urea too?
6. Is the system always neutral? Should H- or H3O+ be added?
7. From which molecule to which does the proton go?
8. What important question is missing?

## First answer (agent), in short
- **0. Real or artefact?** The training AIMD (6 ps runs) very likely holds no transfer, so
  the MLMD event is an extrapolation. Three checks: audit the raw frames for transferred
  H; DFT single points on 20–30 frames around the event; a 1–2 ps AIMD from a
  post-transfer frame.
- **1. Donor and acceptor.**
  - Main: Zn-OH2 -> free urea carbonyl O. Assumed values: [Zn(H2O)6]2+ pKa ~9; uronium
    pKa ~0.
  - Possible: Zn-OH2 -> H2O (H3O+); Zn-OH2 -> Cl- (HCl, thermal hydrolysis at >= 400 K);
    uronium relay; olation to Zn-OH-Zn.
  - Unlikely: free H2O -> urea; urea N-H as donor.
- **2. Charges.** Cells stay neutral; no H-; no net-charged H3O+. Neutral defect cells:
  +1 HCl (excess proton) and -1 HCl (Zn(OH)Cl in place of ZnCl2 + H2O).
- **3. Sampling.** Seed with AIMD umbrella sampling (harmonic restraint, not a rigid
  constraint) along delta = d(O_D-H) - d(O_A-H), 12 windows from -0.7 to +0.9 Å, 2–3 ps
  each, plus a second CV for ion-pair separation. Then biased active learning with a MACE
  committee (LAMMPS + PLUMED, permutation-invariant coordination CVs), selection by
  committee disagreement. Stop at a deviation < ~0.1 eV/Å, F(delta) change < 0.5 kcal/mol
  and barrier error < 1 kcal/mol.
- **4. Temperature.** Sample at 300 and 400 K; avoid 500 K (urea decomposition); science at
  300/350/400 K.
- **5. Weights.** 10–20 % reactive frames with their own weight >= 1; more energy weight
  (MACE stage two); a separate reactive test set; NVE checks; no H2 in the bulk.
- **6. Missing questions.**
  - PBE-D3 accuracy for proton transfer (cluster benchmark vs r2SCAN, wB97M-V,
    DLPNO-CCSD(T)).
  - DZVP vs TZV2P basis.
  - Long range (LES) for separated uronium+/OH-.
  - Nuclear quantum effects (MLIP-PIMD, D2O).
  - An observable tied to experiment: an internal "autoprotolysis" constant.
  - More than one water content.

## Corrections and additions from the literature review (2026-11-30)
- **CP2K restraint (point 3).**
  - CP2K 2024.1 applies K*(delta - TARGET)^2, with no 1/2: K = 60 kcal/mol/Å^2 equals
    k = 120 in the 1/2 k convention. Use K = 30 if 1/2 * 60 was meant, and convert before
    WHAM/MBAR.
  - `INTERMOLECULAR` is mandatory here (global indices).
  - `&FORCE_EVAL / &SUBSYS` must be written as nested sections.
  - Not yet run through CP2K; printing delta(t) for WHAM is not checked.
- **Seeding (point 3).** The published reactive workflows run AIMD only in the reactant
  and product basins, then cross the barrier with the MLIP plus a bias and committee
  selection: ArcaNN (Laage/Stirnemann); Calegari Andrade, Car & Selloni, PNAS 2023. No paper
  found compares umbrella, constraint and metadynamics as data generators; the
  restraint-over-constraint preference is a judgement, not a result.
- **Committee thresholds (point 3).** ArcaNN selects on maximum force deviation, with
  thresholds tightened from 0.2/0.8 to 0.1/0.4 eV/Å, an upper cut that discards unphysical
  frames, and a cap of 50 candidates per system per iteration.
- **Neutral cells (point 2).** Supported: lone H3O+ or OH- cells need a neutralising
  background, so their energies depend on volume and Ewald settings (Atsango et al., JCP
  159, 074101, 2023). Add a cell holding both defects, i.e. uronium+ plus Zn-OH in one
  neutral cell.
- **Reactive fraction (point 5).** The 10–20 % cap is contradicted. Reactive frames were
  ~50 % of ArcaNN's SN2 set and ~88 % of Atsango's; extra non-reactive iterations degraded
  reliability. Let the selection set the fraction; use `config_type_weights` for emphasis.
- **MACE stage two (point 5).**
  - The defaults switch to energy 1000 / forces 100 for the last ~25 % of epochs and drop
    the learning rate to 1e-3.
  - From E:F = 1:10 that is a 100x jump in relative energy weight unless
    `--stage_two_energy_weight` and `--stage_two_forces_weight` are set.
  - Read from MACE `main`; TODO(owner): check the installed version.
- **Long range (point 6).**
  - Short-range models underestimate the ion-separation free energy beyond ~3–4 Å in water,
    which shifts pH by ~2 units, and need > 500 waters to converge (Calegari Andrade et
    al., PNAS 2023). Varner et al. (arXiv:2611.08874) agree.
  - Against that, LES changed nothing for screened NaCl pairs (Hetzel & Stein,
    ChemPhysChem 2026). A short-range vs LES test on the transfer free energy is needed.
  - LES learns from energies and forces alone; dipoles are optional, so "missing dipole
    data" as the cause of the MACE-LES over-structuring is weakly supported.
- **Nuclear quantum effects (point 6).**
  - They lower water's pKa by 4.5 ± 0.9 units (Thomsen & Shiga, JCP 2021), far above a
    1 kcal/mol target.
  - Caveat: on a GGA-trained potential, adding NQEs can make water worse (Atsango 2023), so
    PIMD needs a hybrid-level or validated model.
- **Functional (point 6).** Against MP2 on proton-transfer profiles, PBE's mean error is
  16.1 kJ/mol, about twice B3LYP's 7.9 (Arantes & Řezáč, JCTC 2025). The reactive-water
  MLP papers labelled with TZV2P.
- **Cheap seeding.**
  - GFN1/GFN2-xTB and DFTB3 err by 13.5–15.2 kJ/mol on average on proton-transfer
    energies; DFTB3/3OB has Zn parameters.
  - Use them for geometries only, never as labels.
- **Autoprotolysis constant (point 6).** No MLIP calculation of a pKa or autoprotolysis
  constant in a DES, protic IL or water-in-salt electrolyte was found.
  - Suggested route: each half-reaction against H3O+ (Cheng/Sprik proton insertion), not
    sampling the ion-pair separation.
  - In concentrated LiCl the liquid's electrostatic potential shifts by ~0.55 V (van Hees &
    Zhang, JPCL 2024), so the constant needs an explicit electrostatic reference.
- **Constants (point 1).** The assumed values hold:
  - [Zn(H2O)6]2+ pKa1 = 8.96 ± 0.05 (IUPAC 2013).
  - Uronium pKa = 0.053 ± 0.002, protonated on O (Grant 1983).
  - Urea N-H 26.9 is a DMSO value.
  - Zn2OH3+ forms more easily than ZnOH+ (log K -7.9 ± 0.2), so olation is a real path.
- **Temperature (point 4).** Urea releases HNCO above 152 °C (425 K, Schaber 2004), so
  "near 500 K" overstates the onset. The legacy 500 K frames may hold urea chemistry.
- **Acidity (point 8).** 30 m ZnCl2 has H0 ≈ -2.07 (Jiang et al., Nat. Sustain. 2023; sign
  restored from context). That is below the uronium pKa, so uronium is plausible in
  ZnCl2-rich, low-water media (agent's inference). No experiment shows uronium or urea
  hydrolysis in a Zn–urea electrolyte.
- **Event counting.** Counts of transfer events depend on the event definition (Lagerweij
  et al., JPCB 2026). Fix the definition before the analysis (phase 0 rule).
- **Urea precedent.** A neural-network potential for urea decomposition in water, trained
  with metadynamics-driven active learning (Yang, Bonati, Polino & Parrinello, Catal. Today
  2022), is available on Materials Cloud.

## Second reading of the PDF (agent, 2026-12-01)
- **Arithmetic checked.**
  - Free H2O -> urea, ΔpKa ~14: 2.303 RT x 14 = 19.1 kcal/mol at 298 K. Matches.
  - A 2–3 kcal/mol error changes K by exp(ΔΔG/RT) = 29–150x at 300 K
    (RT = 0.596 kcal/mol). Matches the stated 30–150.
  - Receptive field 2 x 6 Å = 12 Å. Matches.
- **Window count (point 3).** -0.7 to +0.9 Å at 0.12 Å gives 14 windows, not 12; 12
  windows means ~0.145 Å. With CP2K's K(δ - TARGET)^2 and K = 60 kcal/mol/Å^2, the width
  per window is sqrt(kT/2K) ≈ 0.07 Å at 300 K, so 0.12 Å is ~1.7 widths (agent's
  arithmetic; holds only where the free energy is flat). Fix spacing and K in the run doc.
- **HCl path "real at >= 400 K" (point 1)** has no source: front 1 found no
  HCl-release temperature for liquid ZnCl2 hydrates. A hypothesis.
- **TRAVIS (point 1).** The answer says TRAVIS fails because it rebuilds molecules every
  frame. Not supported: the SCM docs say TRAVIS was designed for non-reactive
  trajectories (search summary only; https://www.scm.com/doc/OldReaxFF/travis.html).
  TODO(agent): read the TRAVIS manual on how molecules are assigned across frames
  before reusing any TRAVIS output on frames that hold a transfer.
- **Reviewer's TGA question.** The donor/acceptor table ties Zn-OH2 -> Cl- to a
  reviewer's question on TGA mass loss at 400 K. See `docs/legacy-dataset.md`, point 9.
- **Inputs for the phase-0 draft** (proposals from the answer, not fixed):
  - Audit criterion: an H farther than 1.25 Å from its donor O, or closer to O(urea) than
    to O(water). The PNNL speciation analysis used 1.2 Å for intact water.
  - Mechanism markers per event: does the OH end on Zn or free; was the uronium
    H-bonded to the Zn-bound water before the transfer? A free OH- points to the
    unlikely free-water path (~80 kJ/mol, `context-2026-11-30.md` §5).
  - Checks without DFT: H-H contacts or H2 in the bulk (artefact for sure); energy drift
    in short NVE runs across an event.
  - Pre-organised pair for seeding: Zn-OH2...O=C with O...O ≈ 2.5–2.6 Å.
- **PLUMED CVs named (for later).** n_H(O_urea), a COORDINATION sum with R0 ≈ 1.3 Å;
  n_H(O_w bound to Zn).

Full citations with DOIs: the final review (to be added here) and `docs/references.bib`.
