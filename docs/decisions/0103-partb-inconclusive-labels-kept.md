# 0103. Part B inconclusive: the PBE-D3 labels are kept and their error is reported
- Status: Accepted.
- Date: 2026-12-29. Decided by: owner (Eudes Fileti); proposal and checks by the agent.
  Process: protocol.

## Context
Part B (`docs/phase0-event-audit.md`) measures the error of the label level fixed by
ADR-0102 (PBE-D3, DZVP-MOLOPT-SR-GTH) on cluster single points along δ for E1, E2 and E3.
The reference is RI-MP2/ccGRB-T; RPA@PBE/ccGRB-T is the cross-check (amended 2026-12-29).
The rule: a frame is "reference uncertain" if |ΔE(MP2) - ΔE(RPA)| > 1.0 kcal/mol, and a
channel with more than 3 uncertain frames is inconclusive. The labels are kept if the label
level is adequate in all three channels. Otherwise, an ADR with the owner decides: relabel,
correct (reweighting with a higher level) or report the error.

The provisional reading (`src/partb/read_partb.py` at `c027657`, output in
`runs/phase0/partB/read-provisional-2026-12-29/`, not registered yet) has the reference
complete (54/54 MP2 and RPA points). All levels are complete except full HFX in E2 (b3lyp)
and E3, which job 4854 is still running.
- Uncertain frames, of 8 per channel: E1 4, E2 6, E3 7. The largest MP2-RPA differences are
  1.2817 (E1), 4.1167 (E2) and 5.8268 (E3) kcal/mol, all at δ +0.15.
- By the rule, every channel is **inconclusive**, so every level is inconclusive, the label
  level included. The channel status depends on the reference alone, so the missing
  full-HFX points cannot change any verdict.

## Decision (owner, 2026-12-29)
1. **Keep the labels.** The legacy PBE-D3/DZVP labels and the 1020 umbrella labels stay as
   they are (ADR-0102 stands). The export (`src/dataset/export_labels.py`) and the training
   go ahead.
2. **Report the error.** For each channel, the error of the label level against both
   RI-MP2/ccGRB-T and RPA@PBE/ccGRB-T is reported frame by frame. It is a stated limit of
   every free energy and proton-transfer constant derived from the MLMD.
3. **No relabelling and no correction now.** Part B cannot rank the levels, because the
   reference itself is uncertain. A reweighting correction on MLMD frames (free-energy
   perturbation from PBE-D3 to a higher level) may be proposed later, by a new ADR, as a
   sensitivity check.
4. **No further reference search in CP2K now.** CP2K has no CCSD(T). ccGRB-Q does not run
   in this build (4698). A build with libint lmax >= 5 would measure the basis-set error,
   but not the method gap between MP2 and RPA.
5. **Close Part B.** The final reading runs when 4854 ends and is registered in
   `results/`. Claim ID-6 takes the rule's verdicts: inconclusive in E1, E2 and E3. The
   full-HFX numbers are descriptive.

## Owner's approval and agent's check
Owner, 2026-12-29 (verbatim): "ok, escreve o rascunho do ADR-0103 e deixa o 4854 rodando";
"ok, aprova o ADR-0103 e commita".

Agent's check:
- The reading was recomputed with `awk` from the energies in `points.tsv`, and every frame
  agrees. The production E1 δ +0.70 ΔE (MP2 5.0671, RPA 4.5736 kcal/mol) equals the pB-T2
  values at the same settings (journal 2026-12-13).
- The outcome does not hinge on a marginal frame. E1 δ -0.30 is uncertain by 1.0067
  kcal/mol. If it were kept, E1 would have 3 uncertain frames, and the label level would be
  not adequate there (|e| 5.8592 kcal/mol at δ +0.30). The ADR is needed either way.

Agent's notes, made after the results (descriptive, not a test):
- In frames where MP2 and RPA agree within 0.5 kcal/mol, the label-level error against MP2
  is:
  - E1: 5.8592 (δ +0.30), 5.1979 (+0.50) and 3.3847 (+0.70);
  - E3: -6.9732 (+0.70);
  - E2: -0.8272 (-0.50) and -0.3996 (-0.30).
- In E1 at δ +0.30, every DFT level, hybrids included, is off by 3.5888 (pbe0, full HFX) to
  5.8592 kcal/mol (label level). Relabelling with a hybrid would not obviously bring E1
  within 2 kcal/mol.
- Flaw of this decision (agent): the PBE-D3 error in E1 and E3 likely exceeds the
  2 kcal/mol tolerance, by several kcal/mol at the frames above. At 300 K, 5.9 kcal/mol is
  about 4 pK units (2.0 kcal/mol is about 1.5). The project's headline numbers (free-energy
  profiles, the internal proton-transfer constant) then carry an error of that order, which
  is stated but not reduced. The alternatives (relabel or correct) need a level that this
  benchmark cannot select, and their cost was not measured: the Part B periodic layer did
  not run.

## Consequences
- The status block and `docs/claims.md` (ID-6) record the inconclusive verdicts, and the
  label-level error enters as a limit of the later free-energy claims.
- The export and the copy to SDumont are unblocked (owner's order of 2026-12-11: after the
  Part B verdict). The open points that block training still stand: the legacy-label
  question (`docs/legacy-dataset.md`, points 1 and 8), the SDumont setup, and the training
  protocol and its reading rule.
- A reweighting correction or a DFT check on MLMD frames (ADR-0102, TODO) remain possible
  later decisions.
- The 4854 outputs (full HFX, E2 and E3) are read as descriptive numbers only.
