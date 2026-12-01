# 0101. Legacy ZnCl2:urea:H2O data stay in place, read-only
- Status: Accepted
- Date: 2026-11-30. Decided by: owner (project-start interview)

## Context
The owner's earlier work on the hydrated eutectic ZnCl2:urea:H2O (AIMD, single-point
labels, the MACE model of the accepted MLMD paper) is the starting point of this project.
On neumann it lives in two directories outside the repo:
- `~/zinco-dados-brutos`: top level `300/ 400/ 500/` (6.6G, `du -sh`, 2026-11-30).
- `~/zinco-ml`: top level `full-trajectories/ reftraj/ reftraj_dipole/
  reftraj_dipole.tar.gz` (14G, `du -sh`, 2026-11-30).
Their mapping to the protocol of the paper's SI is in `docs/legacy-dataset.md` (open).

## Decision
Both directories stay where they are and are read-only for the project (ADR-0008). Scripts
read them by absolute path and never write in them. Anything that supports a claim is
registered as `results/legacy-*` with checksums (ADR-0008). The published MACE model and
the MLMD trajectories with the H2O -> urea transfer: TODO(owner): machine and path.

## Owner's approval and agent's check
- Owner, 2026-11-30, interview answer: "Esses dois; resto TODO (Recommended)".
- Agent's check: only the top levels and sizes above were listed; no file was opened.

## Consequences
- Phase 0 reads the legacy labels and trajectories in place.
- Paths of the model and the MLMD go into this project's `CLAUDE.md` when the owner gives
  them (a new ADR only if the decision itself changes).
