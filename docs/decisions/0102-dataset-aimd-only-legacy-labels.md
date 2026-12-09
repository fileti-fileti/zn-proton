# 0102. Dataset from AIMD only; new labels at the legacy level; composition 1:3:1
- Status: Accepted.
- Date: 2026-12-09. Decided by: owner (Eudes Fileti); proposals and checks by the agent.
  Process: protocol.

## Context
Phase 0 Part C runs 51 umbrella windows (E1, E2, E3; PBE-D3 at 400/40 Ry) in the 16:49:17
cell (`docs/phase0-event-audit.md`). The first plan for the new dataset
(`docs/background/proton-qa-2026-11.md`) was committee active learning with a bias,
neutral defect cells and more than one water content. Part B was to choose the label
level, by an ADR after the benchmark. The legacy labels, used by the published model, are
PBE-D3 at 650/65 Ry (`docs/legacy-dataset.md`).

## Decision (owner, 2026-12-09)
1. **No active learning.** The new dataset is the legacy dataset plus labelled frames of
   the Part C windows. No AIMD from post-transfer frames, no neutral defect cells.
2. **Same label level as the legacy labels**, with the legacy label input.
3. **One composition**, the published 1:3:1. The project question is narrowed to it
   (`CLAUDE.md`, Project).
4. **Selection.** 20 frames per window, every 25 fs after 250 fs. Test split by whole
   windows: δ0 = -0.40 and +0.40 of each channel. Method and checks:
   `docs/dataset-umbrella-labels.md`.
5. The training files enter after the labelling, on SDumont.

## Owner's words and agent's check
Owner, 2026-12-09 (verbatim): "mas vamos fazer sem active learning; treinando tudo que for
preciso na força bruta"; "Penso que a rotulagem deve ser feita no mesmo nivel teorico feito
antes."; "Acho que b e c sao desnecessarios." (b: AIMD from post-transfer frames; c:
neutral defect cells); "Os valores de x é esse mesmo: 1:3:1."; "Os arquivos de treino
entram depois da rotulagem; quando já estivemos com o dataset no SDumont."; "25 fs, split
ok, pode reescrever a pergunta".

Agent's check and justification:
- One level keeps the new frames consistent with the legacy labels, which are reused as
  they are. The window forces are not usable as labels: 400 Ry against 650 Ry, and
  possibly the restraint force.
- Checked 2026-12-09: the legacy labels and the windows ran the same CP2K build (2024.1,
  compiled 2024-02-19); the ten legacy `REFTRAJ.inp` are identical; the local
  `BASIS_MOLOPT` copies equal the module's.
- Without active learning, the windows still cross the barrier at the DFT level. Published
  reactive workflows use active learning for that step. The risk moves to configurations
  that the MLMD visits and the AIMD did not. Only a DFT check on MLMD frames detects them.
  The agent proposed that check on 2026-12-09; it is not decided. TODO(owner).
- 25 fs between frames: frames 25 fs apart are still partly correlated (force
  autocorrelation, `docs/dataset-umbrella-labels.md`). The window length limits the
  diversity more than the stride does.

## Consequences
- Part B no longer chooses the label level; it measures the error of the level chosen
  here. Its rule (fixed 2026-12-01) is unchanged and already covers this case. The error
  goes to claim ID-2.
- The dependence on the water content leaves the project question. A later phase may add
  it, with new AIMD.
- The active-learning plan of `docs/background/proton-qa-2026-11.md` (committee, PLUMED
  bias, defect cells) is not followed.
- Labels run on neumann (n12, n09-n11). The merged dataset is assembled on SDumont, where
  training runs.
