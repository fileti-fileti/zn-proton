# CLAUDE.md — zn-proton

Instructions for the agent working in this repo. Personal preferences (tone, name, execution
habits) live in `~/.claude/CLAUDE.md` on each machine, not here. This file holds project
rules and conventions only. Keep it under ~160 lines; history goes to `docs/journal.md`.

## Project
- **zn-proton** (owner, 2026-11-30; narrowed 2026-12-09, ADR-0102): proton transfer,
  hydrolysis and proton activity in the hydrated Zn eutectic ZnCl2:urea:H2O 1:3:1 (the
  published composition; AIMD cell 16:49:17) by reactive MLMD. Question: does water bound
  to Zn transfer a proton (to free urea, to water or to Cl-), and with what free energy?
  Answer: free-energy profiles along the transfer and an internal proton-transfer constant,
  checked against DFT above the label level. Other water contents: not in this project now.
- **Phase 0** (owner, 2026-12-01; replaces the 2026-11-30 gate on the published model):
  (A) audit of the 10 legacy AIMD runs for proton transfers; (B) cluster benchmark of the
  label level for Zn-OH2 -> urea, water and Cl-, in CP2K (`docs/phase0-event-audit.md`).
  New MACE: legacy dataset + Part C frames at the legacy label level, no active learning
  (ADR-0102); the published model and its MLMD are not tested. Out of scope now: Zn metal
  interface and HER, transport (Onsager, transference numbers), acetamide eutectics.
- Legacy, read-only (ADR-0101): neumann `~/zinco-dados-brutos` (AIMD 300/400/500 K) and
  `~/zinco-ml` (trajectories, REFTRAJ labels, labels with dipoles); protocol and open points
  in `docs/legacy-dataset.md`. Published MACE model and its MLMD (SDumont; optional seed
  geometries only): TODO(owner): paths.
- Machines: CP2K labels and AIMD on neumann; training and MLMD on SDumont (not cloned yet).
- Quantum code: CP2K only (owner, 2026-12-01).
- Background: `docs/background/` (scout report, proton-transfer Q&A, literature review);
  the source PDFs sit in `data/background/`, outside git (they hold the funding-proposal
  number).
- Unpublished work: private repo; data and results stay on the owner's machines.
- Started from lab-template `24e4016` (2026-11-30, `docs/new-project.md`); remote
  `template` = `~/git/lab-template.git` on neumann.

## Hard rules
- **Never fabricate** numbers, paths, versions, hyperparameters, job IDs, hashes or
  references. Unknown → `TODO(owner): <question>`, and list it in the report.
- **Fix the reading rule first** (ADR-0017). Before the output of any run that will support
  a claim or a comparison is analysed, the experiment doc fixes the method (quantity,
  analysis parameters, how the error is computed) and, for a comparison, when a difference
  counts (yes / no / inconclusive); `docs/claims.md` gets a *pending* claim with that rule.
  The rule is never changed after the results are seen; a changed rule makes a new claim.
  Benchmarks, dataset generation/labelling, tests and toy jobs are exempt (still ask-first).
- **Decisions** (ADR-0017): no teach-back. The agent proposes in 2–3 lines (what and why),
  the owner answers "ok"/"approved"; the record keeps the answer and the justification.
  ADR only for general choices on physics, protocol, analysis method or infrastructure;
  experiment-specific choices go in the experiment doc, small ones in the journal.
- **Ask first before:** submitting or cancelling **any** job (until per-machine limits are
  set, ADR-0005); deleting or overwriting files the agent did not create; force-push;
  `sudo` or any system-wide change; anything outside the repo. Existing work directories
  (Prussian blue, ZnCl2, AlCl3, ...) are **read-only**.
- **Secrets:** never ask for or write passwords, passphrases, tokens, VPN credentials or keys.
  Give the owner the command; the owner types it.
- **Explain commands:** git, SSH, VS Code and Claude Code commands get one line (what and
  why). Shell and Slurm: no explanation unless unusual.
- **Fair comparisons:** MD/AIMD: same force field or level of theory, protocol and length for
  every system compared, same analysis parameters fixed before the results are seen. MLFF:
  same model and same compute per run; validation data drawn from the training side only;
  test data never influence a choice.
- **Style:** simplest design, surgical changes, a check for every step (then run it). Show
  the diff before editing an existing file.

## Workflow
**Session loop** (one machine per session): `/start-session` (read-only recap,
fast-forward pull) → work the *Now* tasks → `/end-session` (journal, status, ledger,
results, commit, push). Skills in `.claude/skills/`; their facts come from
`python3 scripts/session_facts.py`.

**Tasks** live only in the status block (ADR-0011): *Now* (this session), *Later*
(backlog), *Waiting on owner* (blocked on the owner's decision or a fact). One line each.
A finished task leaves the block and goes to the journal entry (Done or Problems).

**Task loop** — every step has a check; run it and report its output:
1. Decision involved? Propose it in 2–3 lines; owner's "ok" before it is applied; ADR,
   experiment doc or journal as ADR-0017 says.
2. Run that will support a claim or comparison? Copy `docs/experiment-template.md`, fix
   the reading rule and add the *pending* claim before its output is analysed.
3. Job? Ask first; submit from a dir under `runs/`, clean tree, commit recorded.
4. Ended? At `/end-session`: register results, apply the fixed rule to the claim, cost
   from the ledger.

## Two machines
- `origin` is a private GitHub repo (ADR-0012): pull at `/start-session`, push at
  `/end-session`; one deploy key per (repo, machine) behind an ssh alias `github-<repo>`.
  Repos created before ADR-0012 keep their bare `origin` (`~/git/<repo>.git`) until migrated.
- Scripts detect the machine from `hostname` and read `configs/machines/<machine>.yaml`
  (strict YAML subset, unknown keys rejected; `scripts/machine_config.py detect|show|validate`).
  Paths, partitions, modules, envs and cost unit live there, never hard-coded; `unknown`
  marks an unverified fact and is never replaced by a guess.
- Scripts in `scripts/` use the Python standard library only, run on Python >= 3.6
  (neumann `/usr/bin/python3` is 3.6.8) and must not rely on the active conda env
  (neumann auto-activates `deepmd_intel` in interactive shells only).
  Job scripts activate their env explicitly, from the machine YAML.
- neumann: `/home` is NFS-exported to the nodes; `/scratch` exists on the headnode only.
- SDumont: the login node limits CPU time per process (`ulimit -t 1800`); heavy interactive
  work goes to `salloc`/`srun` on a `*_dev` partition. TODO(owner): confirm usage policy.
- CP2K: never guess MPI×threads; copy the layout of the owner's benchmarked SLURM scripts.

## Conventions
- **Journal** (`docs/journal.md`): append-only, newest first, below the marker line.
  Title: `## YYYY-MM-DD — <machine> — <short title>`; fields Goal / Done (commit hashes, job
  IDs) / Results / Decisions / Problems / Next.
- **ADRs** (`docs/decisions/NNNN-title.md`): Context → Decision (who, date) → owner's
  explanation or approval + agent's check → Consequences. Never edit an accepted ADR;
  supersede it (linked both ways). Index and template: `docs/decisions/README.md`.
- **Claims** (`docs/claims.md`): status final / provisional / pending (+ "negative").
  A number not in a claim is not stated.
- **Results** (`results/<name>/`): verbatim copies + `PROVENANCE.json`, via
  `scripts/register_result.py`; never hand-edited. Legacy results enter as `legacy-*`
  (ADR-0008).
- **Cost**: one ledger per machine, `results/cost_ledger_<machine>.csv`, appended by
  `scripts/cost_ledger.py` from scheduler accounting; failed and cancelled jobs count.
  Only jobs submitted under `runs/` (or given with `--jobs`) are charged to the project
  (ADR-0005, ADR-0009, ADR-0010).
- **Runs** record the exact commit (`git rev-parse HEAD`) and refuse a dirty tree.
- **Never in git**: `data/`, `runs/`, `logs/` (gitignored; symlinks to large storage),
  extensions in `scripts/blocked_extensions.txt` (checkpoints, arrays, archives,
  datasets, trajectories), files > 1 MiB. Enforced by `.githooks/pre-commit` →
  `scripts/check_staged_files.sh`.
- Docs in English; chat with the owner in Portuguese (ADR-0006).
- Commit messages: `<type>: <summary>` (feat, fix, docs, chore, test).

## Where things live
| Question | Place |
|---|---|
| What is true now? | status block below |
| What do we do next? | status block: Now / Later / Waiting on owner |
| What happened? | `docs/journal.md` |
| Why is it built this way? | `docs/decisions/` |
| What can we state? | `docs/claims.md` |
| What is it based on? | `results/<name>/` |
| What did it cost? | `results/cost_ledger_<machine>.csv` |
| What does this word mean? | `docs/glossary.md` |
| Who said so? | `docs/references.bib` (entry only after a Crossref/arXiv check) |
| Machine facts | `configs/machines/<machine>.yaml` |
| Python envs (record only) | `envs/<machine>.environment.yml` |
| Agent permissions | `.claude/settings.json` (ask: jobs, push; deny: force-push, `rm -rf`, edits in `results/`) |

## New clone checklist
1. `git config core.hooksPath .githooks` (turns on the pre-commit hook; per clone).
2. Create the `data`, `runs`, `logs` symlinks to the machine's storage (project repos only).
3. Run the tests: `python3 -I -m unittest discover -s tests` (stdlib only).
4. `scripts/machine_config.py detect` prints this machine's name (else add/fix its YAML).

## Status
<!-- BEGIN STATUS -->
- Updated: 2026-12-12 — neumann
- State: phase 0 (`docs/phase0-event-audit.md`): ID-1 final; ID-3 and ID-4 pending (ID-2
  withdrawn 2026-12-11 before any result, replaced by ID-4). Dataset labels complete
  (ADR-0102): `umbrella-v1` 960/960, `umbrella-v1b` 60/60; frame -> job maps in
  `runs/labels/*/label_map.tsv`. δ(t) of the 51 windows: `runs/phase0/umbrella-check-2026-12-11/`
  (not registered). Part B (E1-E3, 2 kcal/mol): 27 frames and 3 clusters in
  `runs/phase0/partB/`; `src/partb/make_cluster_job.py` makes 14 levels + HF-only, with
  pB-T2 options (`d5056d8`). pB-T1 4621: PBE ok; RI-MP2 broken. pB-T1d 4623: ERI_METHOD OS
  breaks RI-MP2 in this build, GPW finite; generator uses GPW since `b69bdce`. D3 names of
  revPBE, BLYP, PBE0, revPBE0, B3LYP present in this build. pB-T2 4624 RUNNING on n12
  (`tests/T2`, 52 inputs, E1 δ ±0.7; rule in journal 2026-12-12): A, B, C complete,
  preliminary choices 600/40, margin 4 Å, HF MGRID 600 (not registered). pB-T2b 4625 RUNNING
  on n12's other socket (`tests/T2b`, 12 inputs, choices vs tight reference on E1-E3; rule in
  journal 2026-12-12, pB-T2b entry); its E2 tight pair aborted (wavelet solver, 625-point
  grid; journal 2026-12-12, last entry). pB-T2c approved (7 inputs). Not on SDumont.
- Now (neumann):
  - pB-T2b 4625: when it ends, ledger; read by its 0.1 kcal/mol rule (journal 2026-12-12).
  - pB-T2 4624: when it ends, ledger; read by the 0.1 kcal/mol rule (journal 2026-12-12);
    chosen settings into the generator defaults and the Part B doc.
  - Register pB-T1, pB-T1d and pB-T2 together (owner, 2026-12-12); pB-T2b too if the owner agrees.
  - pB-T2c (approved 2026-12-12): generate at the pB-T2 MP2/RPA settings, `--check`, submit.
  - Then Part B on the 27 frames x levels; claim ID-4.
- Later:
  - Labels to extxyz + manifest + sha256 from `label_map.tsv` (after Part B); copy neumann
    → laptop → SDumont; merge there.
  - OVL in `umbrella_check.py`, register the δ run; Part D (MBAR), claim ID-3 (after Part B).
  - Part B periodic layer (E1, descriptive).
  - Part B RPA cross-check basis (ccGRB-T only or T and Q): propose after pB-T2c.
  - Before Part B: wavelet-solver setup check with 112 ranks for every (channel, settings) cell.
  - Read the published article once copied; paper plan (analyses: journal 2026-12-09).
  - `docs/references.bib`: verified entries from the literature review (2026-11-30).
  - SDumont clone and setup (ADR-0012).
- Waiting on owner:
  - pB-T2b E2 fix: tight reference at margin 11.25 Å (edge 35.0 Å), 2 inputs in `tests/T2b2`,
    after 4625 (journal 2026-12-12, last entry).
  - r2SCAN-D3: D3(BJ) parameters of the original paper via D3BJ_SCALING (checked at the
    source), or drop r2SCAN from Part B.
  - Whether the legacy labels of `~/zinco-ml/reftraj` are the published model's training
    labels (`docs/legacy-dataset.md`, open points 1 and 8).
  - DFT check on MLMD frames as validation of the trained model: yes or no (ADR-0102).
  - Copy `acs.jpcb.6c04316.pdf` to `data/background/` (scp given 2026-12-09); it may give
    the citation of the published paper.
  - Paths of the published MACE model and its MLMD.
- Last sync — neumann: 2026-12-12, end-of-session commit on top of `a87fbc4`
- Last sync — sdumont: never (not cloned)
<!-- END STATUS -->
