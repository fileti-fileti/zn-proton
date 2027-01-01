# Journal

Append-only. Newest entry first, directly below the marker line.
Title: `## YYYY-MM-DD — <machine> — <short title>`.

```
## YYYY-MM-DD — <machine> — <short title>
- Goal: ...
- Done: ... (each item with its commit hash and job ID)
- Results: the conclusion and the few numbers that carry it, linked to the doc
- Decisions: proposals with the owner's ok; ADRs added or changed (ADR-0017)
- Problems: what failed, with job IDs and error lines (root cause)
- Next: concrete steps
```

<!-- NEW ENTRIES BELOW -->

## 2027-01-01 — sdumont — Validation split, training job generator, foundation evaluation submitted
- Goal: `/start-session`; owner: "ok, grava o split e me mostra o diff dos scripts"; "ok, aplica o
  patch, commita e submete a avaliação da foundation"; "pusha o commit".
- Done:
  - Fast-forward pull of 2 commits, to `66bfb5f`.
  - Dataset v2 and the atom references arrived (owner's copy): every line of `v2/sha256sums.txt` and
    `atom-refs.sha256` OK; train 3987, test 843 frames.
  - `runs/train/v1/data` by `split_train.py` at `66bfb5f`: train 3737, valid 198, dropped 52, as the
    protocol; checksums OK.
  - `9f4b857`: `src/train/make_train_job.py` (foundation evaluation, timing and seed jobs; does not
    submit) and 5 tests, `configs/train/v1.yaml`, protocol steps 3-5, `conda_sh` of SDumont. The
    options of `v1.yaml` were read back with the argument parser of the installed MACE.
  - 11804748 (`runs/train/v1/foundation-eval`, 1 V100, `sequana_gpu`, limit 1 h; owner ok): RUNNING
    since 19:17; `pred_valid.xyz` written with 198 frames, `pred_train.xyz` not yet (19:27).
  - Cost: `cost_ledger.py add --since 2026-11-18`: 0 rows (11804748 had not ended). No ledger file
    yet on SDumont: the next `add` still needs `--since`.
- Results: none for a claim. Findings on MACE 0.3.15 (`docs/training-protocol.md`):
  - On one GPU `patience` only logs "Stopping optimization"; the training goes on (source, and the
    owner's `pb` logs). Each seed takes the 130 epochs; the best checkpoint is kept.
  - The validation loss carries `config_type_weights`: the umbrella frames hold 88 % of its weight.
  - A restart starts from the best checkpoint and forgets its loss: one job per seed, no restart.
- Decisions (owner ok to the patch): timing job = the seed-1 job with one epoch on `sequana_gpu`,
  not a subset on `_dev`. The reading rule of ID-7 is unchanged.
- Problems:
  - `sequana_gpu_dev` takes one submitted job per account, and 11804735 (dmim-proton) holds it until
    11804707 ends.
  - The owner's dmim-proton jobs exclude sdumont8042; the reason is not recorded there. Kept in the
    generator. TODO(owner): why?
- Next: when 11804748 ends: 198 and 3737 predictions, `shift_e0s.py` on the login node, generate the
  timing job and submit it (ask first); then the cost estimate and the three seeds (ask). neumann:
  4856, final Part B reading.

## 2027-01-01 — neumann — Dataset v2 built, legacy AIMD functional settled
- Goal: `/start-session`; owner: "o q tenho q levar para SDumont para inicar os treinos? Já ta tudo
  pronto?"; "ok, lança no ledger e me mostra o diff dos docs"; "aplica, commita e pusha."
- Done:
  - Fast-forward pull of 4 commits, to `c131ced`.
  - 4869-4871 COMPLETED, 123/123 SCFs converged. Label map
    `runs/labels/legacy-extra-test-v1/label_map.tsv`; `runs/labels/export-v2` (4 sets, 1430 frames);
    `runs/dataset/v2` (train 3987, test 843, 240 MB), all at `c131ced` (owner's ok of 2026-12-31).
  - Checks of v2: sha256; ASE 3.28 reads both files; 54 sampled frames against the CP2K files: max
    4.4e-11 eV, 5.0e-11 eV/Å, positions exact; no run or window in both train and test;
    `split_train.py` without `--out`: 3737/198/52, as the protocol.
  - `runs/dataset/atom-refs.sha256`: the six atom outputs (H N O Cl Zn from v1, C from v1c).
  - `c3def3e`: docs (v2, functional, cutoff, merge on neumann, DFT on MLMD frames) and ledger: +3
    rows (4869-4871), 882.6667 core-hours.
  - Copy commands given to the owner (neumann -> laptop -> SDumont).
- Results: none for a claim. Findings (`docs/legacy-dataset.md`, Checked on neumann):
  - The ten legacy AIMD runs are PBE-D3, as ID-1 says: label minus AIMD energy on the same frames has
    means of 0.0196 to 0.0214 Ha per cell.
  - `300/set-1/PRODUCTION.inp` is the input of another system (BLYP-D3, with Na, S and F). Our doc
    had taken 350/40 Ry and EPS_SCF 1e-6 from it; the SI gives the same three values. The inputs of
    set-4 and set-10 say 400/40 Ry and 1e-7. The energies fit 400 Ry (51 umbrella windows: 0.0194 to
    0.0210 Ha); 350 Ry was not compared.
  - The energies in the umbrella outputs include the restraint energy. The labels do not.
- Decisions: none new.
- Problems: none in the jobs. 4856: 24 of 27 points ended, all converged (18:59); ~2.5 h per point.
- Next: neumann: 4856 ends ~01:30 of 2027-01-02, then the final Part B reading. Owner: copy v2 and the
  atom references; AIMD cutoff and SI. SDumont: `split_train.py --out`, job scripts (none written
  yet), foundation evaluation and `shift_e0s.py`, timing job (ask first).

## 2027-01-01 — sdumont — Training scripts, small-omat-0, published model found
- Goal: `/start-session`; owner: "ok, escreve os três scripts e me mostra o diff"; "aplica"; "pode
  baixar o small-omat-0"; "ok, aplica o diff e commita".
- Done:
  - Fast-forward pull of 29 commits, to `12c42ca`.
  - `c93cd1f`: `src/train/split_train.py`, `shift_e0s.py`, `eval_model.py` and their tests (10); facts
    read on SDumont in `sdumont.yaml`, `docs/training-protocol.md`, `docs/legacy-dataset.md`,
    `docs/dataset-umbrella-labels.md` and a comment of `export_labels.py`.
  - Checks of the scripts: the tests catch 8 of 8 errors planted in the code. Toy of 12 atoms on the
    login node (CPU, scratch, not kept): the starting errors predicted by `shift_e0s.py` equal the
    `Initial:` line of MACE, with MACE-MP-0 small (48.19 meV/atom, 819.97 meV/Å) and with
    small-omat-0 (50.54, 901.36); `eval_model.py` equals the error table of MACE (118.9, 686.8). The
    δ-force bias was tested on synthetic data only.
  - `ee6dddf`: `small-omat-0` at `data/foundation/mace-omat-0-small.model`; sha256 = the GitHub digest.
    It loads in `mace_env`: float64, one head (`omat_pbe`), 89 elements, r_max 6 Å.
  - Copy commands given to the owner (laptop): `runs/dataset/v2` and `atom-refs-v1*`, neumann ->
    laptop -> SDumont, with checksums.
  - Cost: `cost_ledger.py add --since 2026-11-18`: 0 rows; 161 ended jobs outside the project
    skipped. No ledger file yet on SDumont: the next `add` still needs `--since`.
- Results: none for a claim. Findings (`docs/legacy-dataset.md`, Checked on SDumont):
  - Published model: `zncl2/mace_sr/training/zncl2_lammps_f64.model`, loaded by the MLMD inputs in
    `zncl2/mace_sr/md/production/`. Trained on 2737 frames, test file of 576 (SI: ~2,800 and 600);
    log ends at epoch 186, no stage two.
  - Its xyz files use the same keys and slightly different constants: never mix them with ours.
  - MACE 0.3.15 in `mace_env`; limits of the account per partition in `sdumont.yaml`.
- Decisions (owner ok): `scheduler_patience` 5 in the training protocol. The MACE default, 50, is above
  `patience` 20, so the training would stop before any learning-rate drop. The reading rule of ID-7
  is unchanged. `small-omat-0` downloaded (ASL licence).
- Problems:
  - The 0.5 eV/atom check of the protocol cannot fail because of the E0s (the shift zeroes the mean):
    the comparison with the `Initial:` line was added.
  - `zncl2/PROJETO.md` says the AIMD functional was BLYP-D3; `PRODUCTION.inp` of set-1 says PBE-D3.
    Not settled for the other nine runs, and ID-1 says PBE-D3.
  - 4869-4871 and 4856 are on neumann: not seen from here.
  - `tests/` 51 of 52: `test_empty_ledger_uses_status_date` expects "since 2026-" and the status date
    is now 2027-01-01. The year is fixed in the test; `session_facts.py` is right. Fix proposed to
    the owner, not applied. The other suites pass (59, 33, 10).
- Next: fix of that test (owner's ok; `lab-template` may have the same line). neumann: 4869-4871, `export-v2`, dataset v2, the functional in the ten `PRODUCTION.inp`, 4856.
  Owner: copy v2 and the atom references to SDumont. SDumont: `split_train.py`, then the timing job
  (ask first).

## 2026-12-31 — neumann — Carbon E0, extra test frames, export for v2, training protocol fixed
- Goal: `/start-session`; owner: "ok, submete o átomo C e prepara os 123 frames"; "SIM" (submit C
  with MAX_SCF 400, apply the diff, generate and submit the 123 test frames); "ok, aplica o diff,
  commita e gera o v2 depois"; "ok, aprovo as 7 propostas, passa o rascunho pra docs"; "commita,
  pusha e encerra a sessao".
- Done:
  - Checked: 4858-4864, 287/287 frames with the SCF converged; label map written
    (`runs/labels/legacy-extra-v1/label_map.tsv`). 4856: the 9 pbe0 points ended with every ERI in
    core (0 computed on the fly), ~9,000 s per input.
  - Carbon atom: 4867 (`runs/dataset/atom-refs-v1b`, OT/CG) failed; 4868
    (`runs/dataset/atom-refs-v1c`, OT/CG, inner MAX_SCF 400) converged. Inputs derived from
    `atom-refs-v1` by `sed`; the changes are in each `job.json`.
  - `75afb3b`: `select_legacy_extra.py --split` (dataset 56/56). `runs/labels/legacy-extra-test-v1/`:
    123 frames of the test runs (sets 5, 8, 10; 41 per run, 2000-3000 fs, every 25 fs); 3 jobs,
    4869-4871 on n09 (owner ok), `--check` 3/3. 4869 RUNNING since 06:29.
  - `9bc6aaf`: `export_labels.py` and `build_dataset.py` accept the legacy extra sets (dataset
    59/59, repo 52/52). Rehearsal in scratch (not kept): the umbrella `train.xyz` and `test.xyz`
    byte-identical to `export-v1`; 25 extra frames equal the CP2K files within 1.3e-8 eV and
    5e-11 eV/Å; ASE 3.28 reads them; v2 without the 123 test frames: train 3987, test 720.
  - `70258a6`: `docs/training-protocol.md`, reading rule fixed; claim ID-7 pending.
  - Ledger: +10 rows (4857-4864, 4867, 4868), 2167.8579 core-hours; 2 ended jobs outside the
    project skipped. Glossary: 4 terms.
- Results: none for a claim. Findings:
  - C atom at the label level: -5.37916236546722 Ha, spin density 2.0054, S**2 2.0024 (ideal 2).
    The six E0s are complete.
  - Train side of the v2 rehearsal: within one config type the label energies vary by 1.41-2.80
    meV/atom (standard deviation), about the published test energy RMSE (1.9 meV/atom over three
    temperatures). An energy RMSE says little alone.
  - MACE source (v0.3.13 and `main` 0.3.17): the default keys are REF_energy and REF_forces, and
    `multiheads_finetuning` is True by default; `small-omat-0` is absent in v0.3.13 and present in
    v0.3.14. The MACE fine-tuning guidance advises lr 1e-3, clip 1.0 and no stage two; the published
    model used lr 0.01 and clip 10.
- Decisions (owner ok to the agent's 7 proposals; `docs/training-protocol.md`): foundation
  `small-omat-0`; naive fine-tuning, 3 seeds, seed 1 to MLMD; E0s from the label-level atoms plus one
  constant per atom; umbrella weight 3.0; validation by time; limits 31 meV/Å and 43 meV/Å; DFT on
  MLMD frames, yes (closes the open point of ADR-0102). The agent added, before any test error:
  minimum image, the SE formula, the pooled legacy RMSE and the rule for an aborted seed 1.
- Problems:
  - 4857 (carbon) and 4867: "SCF run NOT converged" (qs_scf.F:605). OT/DIIS stalled at gradient
    1.3e-7; OT/CG oscillated and stopped at the 100-step inner limit. An inner loop that ends between
    1e-7 and 1e-6 aborts (glossary, Outer SCF). Energies of the three runs agree within 3.1e-7 Ha.
- Next: when 4869-4871 end with 123/123 converged SCFs: label map of `legacy-extra-test-v1`,
  `runs/labels/export-v2` (umbrella-v1, umbrella-v1b, legacy-extra-v1, legacy-extra-test-v1),
  `runs/dataset/v2` (owner ok given), then checks (sha256, sample against CP2K, ASE). Scripts of the
  training protocol. 4856, then the final Part B reading.

## 2026-12-30 — neumann — Dataset v1 built; atom references and extra legacy labels submitted
- Goal: `/start-session`; owner: cancel 4854 and resubmit the E3 full HFX in core; review what
  is missing to train the new model; "ok, monta o dataset no neumann e prepara os inputs dos
  átomos"; "ok, submete os átomos e prepara os jobs dos frames extras"; "ok, submete os 7 jobs
  de rotulagem no n09"; `/end-session`.
- Done:
  - 4854 cancelled 05:25:17 (owner ok); ledger `8271ca8`: +1 row, CANCELLED, 2338.8711
    core-hours.
  - `4361dd0`: option `hfxmem=<MiB>` (HFX MAX_MEMORY per rank, suffix `_hm<MiB>`) in
    `src/partb/make_cluster_job.py`, accepted by `read_partb.py` (partb 33/33, repo 52/52).
    The 27 E3 inputs differ from the old ones only in MAX_MEMORY and PROJECT; `cp2k.psmp
    --check` 27/27. 4856 pB-hfx-E3 (`runs/phase0/partB/prod/hfx-E3-hm`, `hfxmem=11500`, n12,
    112 MPI x 2, limit 5 d; owner ok) RUNNING.
  - `ce8ddcd`: `src/dataset/build_dataset.py` and `make_atom_refs.py` + tests (dataset 52/52).
    `runs/dataset/v1/`: train 3700 (legacy 300/400/500 K 1300/1000/500 from sets 1-4, 6-7, 9;
    umbrella E1/E2/E3 300 each), test 720 (legacy 200 per temperature, sets 5, 8, 10;
    umbrella 40 per channel). sha256 OK (4 files); 24 legacy frames equal the CP2K files
    within 1.3e-9. No validation split inside `train.xyz`.
  - 4857 atom-refs (`runs/dataset/atom-refs-v1`, H C N O Cl Zn, UKS, label level, n09; owner
    ok) RUNNING: H converged, C in its SCF.
  - `daecbf1`: `src/dataset/select_legacy_extra.py` + tests (dataset 55/55).
    `runs/labels/legacy-extra-v1/`: 287 unlabelled frames of the 7 training runs (41 per run,
    2000-3000 fs, every 25 fs). 7 jobs, one per run, 4858-4864 on n09, singleton chain (owner
    ok); `--check` 7/7. PENDING behind 4857.
  - End of session: ledger 0 rows added (0 ended jobs outside the project skipped).
    Glossary: "Dataset v1", "legacy-extra-v1", "Atom reference (E0)".
- Results: none for a claim. Findings:
  - The legacy labels cover about 1 ps per run (1000.5 to ~1934-1980 fs), 1 fs apart, not the
    5 ps of the SI. Their trajectories go to 3000 fs. The published SI may need a correction
    if the published model used them.
  - set-4 relives stretches after AIMD restarts (near-identical geometries at new times): 82
    of its 973 labelled frames dropped by geometry (0.01 Å).
  - H atom at the label level: -0.464002 Ha, spin density 1.0. Interactive tests in scratch
    (not kept), 9 Å box: TZV2P-MOLOPT-PBE-GTH-q1 -0.498441, ccGRB-T -0.499805; the label basis
    gives the same value in 9 and 12 Å boxes. The error is the DZVP-MOLOPT-SR contraction for
    the free atom, not the box or the grid. At fixed composition an E0 error is a constant in
    the total energy; forces do not change.
- Decisions: owner ok to build the merged dataset on neumann, not on SDumont (changes ADR-0102
  item 5). E0 level: proposed, not decided (keep the label level; compare with MACE-MP-0 on
  SDumont and correct the constant if large).
- Problems:
  - 4854, E3 full HFX: at MAX_MEMORY 6000, 41 % of the ERIs were recomputed at every SCF step
    (~2160 s per step). Whether 11500 keeps them all in core: not seen yet in 4856.
  - The agent first gave ~600 core-hours for the extra labels, from n12 timings. From n09
    timings: ~2.2 h per job, ~16 h for the chain, ~2000 core-hours in the ledger unit.
  - Sound alerts (user hooks, port 47123) not heard: a dead SSH connection held the port. It
    is free since 05:45; the owner reloads the VS Code window, then the agent retests.
  - n10 is `down*` ("Not responding") as well as n11.
- Next: check 4856 (HFX memory), 4857 and 4858-4864; ledger; label map and export of
  `legacy-extra-v1`; dataset v2; then the copy to SDumont and the training protocol.

## 2026-12-29 — neumann — Real label export (export-v1)
- Goal: owner: "ok, roda o export real agora", after the end-of-session commit `71fe6e2`.
- Done:
  - `python3 -I src/dataset/export_labels.py runs/labels/umbrella-v1 runs/labels/umbrella-v1b
    --out runs/labels/export-v1` on a clean tree at `71fe6e2`: exit 0, 9 s. 1020 frames, 491
    atoms per frame, cell 17.8594 Å; train: umbrella-v1 E1 300, E2 300, E3 240, umbrella-v1b
    E3 60; test: E1 40, E2 40, E3 40. Keys `energy`/`forces`, eV and eV/Å with the legacy
    constants.
  - Checks: `sha256sum -c sha256sums.txt` OK (4 files); `export.json` commit `71fe6e2`;
    `train.xyz`, `test.xyz`, `manifest.tsv` byte-identical to the dry run of this session
    (ASE 3.28 read, 27 frames vs CP2K within 5e-11).
  - Copy commands given to the owner (laptop): neumann -> laptop -> SDumont
    `/scratch/acmes/eudes.fileti3/projects/zn-proton-store/runs/labels/export-v1`, then
    `sha256sum -c sha256sums.txt` there.
- Results: none (dataset generation).
- Decisions: owner, "ok, roda o export real agora": the export runs before the final Part B
  reading (ADR-0103 keeps the labels; the order of 2026-12-11 waited for the Part B verdict).
- Problems: none. Open: extxyz keys and constants not yet checked against the legacy MACE
  files; a re-export with `--energy-key`/`--forces-key` goes to a new dir.
- Next: owner copies export-v1 to SDumont; merge with the legacy dataset there; 4854 and the
  final Part B reading as in the entry below.

## 2026-12-29 — neumann — Part B read: inconclusive in E1-E3 (ADR-0103); export and reader tools
- Goal: `/start-session`; owner: "o que ainda falta para estarmos prontos para treinar o
  modelo MLFF?", then the label export script, the ledger, the n12 resubmission, the Part B
  reference amendment, the Part B reader and its provisional reading; `/end-session`.
- Done:
  - `/start-session`: in sync with `origin/main` at `d9d04b2`, tree clean, nothing pulled.
    Idle-node hook: n09 128/128, n12 448/448 CPUs free. Ended since 2026-12-24: 4697 FAILED
    (51/54; 3 RPA inner SCF loops reached 100 OT DIIS steps, gradient 3-9e-7 > EPS_SCF 1e-7);
    4698 FAILED (27/27 ccGRB-Q aborted at start, `libint2_init.cc:157 ... max_am <= 4`);
    4699 NODE_FAIL on n12 2026-12-26 11:42:34 (40/81 done); 4851-4853 COMPLETED on n11
    (24/24 converged, 0 hfx:587 warnings, empty `.err`). n11 `down*` ("Not responding")
    since 2026-12-26 11:42:34, still at the end of the session.
  - MLFF readiness, for the owner: five fronts (Part B verdict; export; the legacy-label
    question; SDumont setup; training protocol and its reading rule).
  - `359fc47`: `src/dataset/export_labels.py` + 10 tests (dataset 44/44, repo 52/52; two
    negative controls fail); `docs/dataset-umbrella-labels.md` Output (owner ok). Dry run in
    the session scratchpad (not kept): 1020 frames pass (train 900, test 120); ASE 3.28 reads
    them; 27 sampled frames equal the CP2K files within 5e-11 (eV, eV/Å), positions exact.
  - `272d0e7`: ledger +6 rows: 4697 FAILED 6754.3467, 4698 FAILED 10.0178, 4699 NODE_FAIL
    4309.1378, 4851 543.6533, 4852 818.5067, 4853 829.7867 core-hours.
  - Resubmitted on n12 at `272d0e7`, 18:58:48 (owner ok): 4854 pB-hfx-full-pl (41 inputs
    left; the 0-byte `.out` of the input 4699 was running renamed `.out.partial-4699`) and
    4855 pB-rpa-rerun2 (`prod/rerun-scf2`: the 3 RPA with `maxscf=300`; inputs differ from
    4697's only in PROJECT and MAX_SCF; `cp2k.psmp --check` 3/3). 4855 COMPLETED 20:23:40:
    3/3 "SCF run converged" (121, 177, 159 steps), RPA energy printed, empty `.err`.
  - `29716a5`: Part B amended (owner ok): reference RI-MP2/ccGRB-T alone (ccGRB-Q does not
    run in the module's libint); ID-6 replaces ID-5; glossary ccGRB-T/Q.
  - `c027657`: `src/partb/read_partb.py` + 6 tests (partb 31/31, repo 52/52; 6 negative
    controls fail as they should); Part B reading rule specified before any production
    energy was read (output selection, cost; owner ok); ledger +1 row, 4855 COMPLETED
    316.8356 core-hours.
  - Provisional reading at `c027657`: `runs/phase0/partB/read-provisional-2026-12-29/`
    (`points.tsv`, `profiles.tsv`, `verdicts.tsv`, `read.json`; not registered). Inventory:
    every point ok except full HFX E2 b3lyp (1/9) and E3 (0/27); one duplicate (E1 δ -0.70
    pbe0-ADMM, 4645 and pB-T4a) agreeing within 1e-6 Ha.
  - `378a1e5`: ADR-0103 accepted; `0f529bd`: ADR index.
  - End of session: ledger 0 rows added (0 ended jobs outside the project skipped); 4854
    RUNNING on n12. Glossary: "Reference uncertain (Part B)", "Valid output (Part B
    reading)", "Label export".
- Results (provisional reading by the Part B rule; claim ID-6 is filled from the final,
  registered reading):
  - Reference uncertain frames, of 8 per channel: E1 4, E2 6, E3 7; largest |ΔE(MP2) -
    ΔE(RPA)| 1.2817, 4.1167, 5.8268 kcal/mol, all at δ +0.15. Every channel inconclusive,
    every level with it; the labels go to an ADR with the owner -> ADR-0103.
  - Checks: an `awk` recomputation from `points.tsv` agrees frame by frame; the production
    E1 δ +0.70 ΔE (MP2 5.0671, RPA 4.5736 kcal/mol) equals pB-T2.
  - Agent's notes after the results (not a test): in ADR-0103 (label-level errors at the
    frames where MP2 and RPA agree within 0.5 kcal/mol).
- Decisions (owner):
  - "ok, começa pelo script de export"; "ok, aplica o diff no doc e commita"; "ok, faz o
    ledger dos 6 jobs"; "ok, commita o ledger"; "ok, reenvia o hfx-full-pl e os 3 RPA no n12".
  - Part B reference: "ok, escreve o diff da emenda com RI-MP2/ccGRB-T"; "ok, aplica o diff
    e commita; não abri as energias" (the owner had not opened the production MP2/RPA
    energies).
  - "ok, faz o ledger do 4855 e começa o script de leitura"; "ok, aplica o diff, commita e
    roda a leitura provisória" (output selection and cost, specified before the reading).
  - ADR-0103 (labels kept, error reported, no relabelling or correction now, Part B closes
    with the final reading): "ok, escreve o rascunho do ADR-0103 e deixa o 4854 rodando";
    "ok, aprova o ADR-0103 e commita"; "ok, aplica a linha no índice e commita".
- Problems:
  - 4698: the module's libint accepts angular momentum up to 4; ccGRB-Q aborts at start.
    Root cause of the Part B amendment (T -> Q extrapolation dropped).
  - 4697: 3 RPA inner SCF loops converged slowly (energy changing ~1e-8 Ha per step at 100
    steps); `maxscf=300` (4855) fixed them.
  - 4699 NODE_FAIL on n12 at the time n11 stopped responding (2026-12-26 11:42:34); cause
    unknown (owner's admin matter).
- Next:
  - Follow 4854 (n12); ledger when it ends; final Part B reading with the same dirs,
    register it, fill ID-6 and the label-level error per channel against MP2 and RPA.
  - Real label export: owner decides now or after the final reading.
  - Before training: the legacy-label question, extxyz keys and constants, SDumont setup,
    training protocol with its reading rule.

## 2026-12-24 — neumann — End of session: E3 ADMM energies read; E3 ADMM queued on n11 (4851-4853)
- Goal: owner: "ok, aprova a emenda e commita; espera o n11", then "sim, submete já os 3 em
  cadeia no n11"; `/end-session`. The earlier work of this session (backfill of 2026-12-17
  22:30, 4697 released, pB-T6 written, run and read) is in the entry below.
- Done:
  - `9aa19f2`: Part B Settings amended (owner ok): E3 ADMM energies are read (pB-T6 holds);
    journal with the pB-T6 result; ledger 4850.
  - 24 E3 ADMM inputs generated at `9aa19f2` (`pairlist=full`, host amd, n11, walltime
    1-00:00:00): `prod/admm-E3-pbe0-pl` (6; δ -0.70, +0.00, +0.70 ran in pB-T4b and pB-T5),
    `prod/admm-E3-revpbe0-pl` (9), `prod/admm-E3-b3lyp-pl` (9). Check: the pbe0 δ -0.50 input
    differs from the pB-T4b δ -0.70 input only in PROJECT and the coordinate file; submit.sh
    layout identical to pB-T4b.
  - Submitted 11:50:07 (owner ok): 4851 pB-admm-E3p, 4852 pB-admm-E3r (afterany:4851), 4853
    pB-admm-E3b (afterany:4852), all on n11. Scheduler priority/basic (FIFO) with backfill:
    they wait behind 4848 (other project, pending on n11). pB-T4b and pB-T5 took 3384-3443 s
    per E3 input on n11.
  - 4697 pB-ref-T-pl RUNNING on n12 (1:33:59 at the end-of-session facts); 4698, 4699 after it.
  - Ledger: 0 rows added (7 ended jobs outside the project skipped). Glossary: "Hybrid offset
    (Part B)".
  - Registered (owner: "sim, registra os quatro"): `read_tests.py` summary.tsv in T4a, T4b, T5,
    T6; `register_result.py --update partb-tests` with per-dir patterns (a first `*/` run also
    caught T3-restart, not asked for; redone without it): 139 files, `--check` OK; the 101
    files of the earlier registration unchanged (path and sha256).
- Results: none beyond pB-T6 (entry below).
- Decisions: Part B Settings amendment, E3 ADMM energies read (owner: "ok, aprova a emenda e
  commita"); E3 ADMM on n11, queued now (owner: "sim, submete já os 3 em cadeia no n11").
- Problems: n11 runs 4845 and has 4848 queued (other project, no time limit): the start of
  4851 is unknown.
- Next: follow 4697-4699 (n12) and 4851-4853 (n11), ledger when each ends; then read Part B by
  its rule and claim ID-5.

## 2026-12-24 — neumann — Backfill 2026-12-17 22:30 (pairlist=full, 4697-4703); 4697 released
- Goal: `/start-session`; owner: "pode soltar o 4697 e fazer ledger e journal".
- Done:
  - 2026-12-17 22:30, after the 2026-12-17 entry, no journal entry then (backfilled from
    `3b55432` and `runs/phase0/partB/prod/submitted.log`): `3b55432` amends Part B Settings
    (`pairlist=full` for every HFX level; E3 ADMM energies not read until pB-T4 item (b) for
    E3 is settled). scancel 4655-4657 (n12 chain without `pairlist=full`). Submitted at
    `8693594` from `runs/phase0/partB/prod/`: 4697 pB-ref-T-pl (n12, held; 54 inputs), 4698
    pB-ref-Q-pl (afterany:4697; 27), 4699 pB-hfx-full-pl (afterany:4698; 81); on n09, in an
    afterany chain, 4700 pB-admm-E1 (11), 4701 E2 pbe0 (8), 4702 E2 revpbe0 (9), 4703 E2
    b3lyp (9). All 199 inputs carry `MIN_PAIR_LIST_RADIUS -1` (grep). E3 ADMM inputs not
    generated.
  - 4700-4703 COMPLETED 2026-12-18 03:41:04, 08:54:21, 14:47:23, 20:44:10 (n09, 128 ranks;
    elapsed 18661, 18797, 21182, 21407 s): 37/37 outputs "SCF run converged", 0
    hfx_energy_potential.F:587 warnings, empty `slurm-*.err`. E1 walls 1615-1810 s per input.
  - 2026-12-24 10:16:26 `scontrol release 4697` (owner ok): RUNNING on n12 since 10:16:27,
    next to 4841 (other project, 112 CPUs); 4698, 4699 follow.
  - Ledger: +4 rows, 4700-4703 COMPLETED, 663.5022, 668.3378, 753.1378, 761.1378 core-hours.
- Results: none read. The E1/E2 ADMM energies wait for the Part B reading rule (all levels in).
- Decisions: 2026-12-17 22:30, owner "sim, pode gerar e submeter" (quoted in `3b55432`):
  `pairlist=full` for every HFX level; regenerate and resubmit the n12 chain and the E1/E2
  ADMM inputs; E3 ADMM energies not read until item (b) for E3 is settled. 2026-12-24:
  release 4697 (owner ok). 2026-12-24: pB-T6 instead of the pB-T4 rule's next test (OT CG
  or another aux basis), which tests the SCF state and the ADMM error, not the predicted
  range that failed; host `n12s`, 16 MPI x 1 on n12, shared (owner: "ok, aprovado: escreve
  o script e submete o pB-T6").
- Criterion of pB-T6, fixed before the submission (owner ok above). Question: does the E3
  failure of pB-T4 item (b) come from the predicted range rather than from the energy?
  Composition (`clusters.json`): E1 = ZnCl2 + 3 urea + 3 water (122 valence electrons), E3 =
  2 ZnCl2 + 6 urea + 2 water (212), so E3 = 2 E1 - 4 water; the electron scaling of item (b)
  gives each water 8/122 of o1, w = 0.043928 Ha. Model: the offset o = E(pbe0-ADMM) -
  E(PBE-D3/TZV2P) is additive per molecule, o3 = 2 o1 - 4 w. Data: o1 = 0.669898 Ha (E1 δ
  -0.70: -273.674451105 T4a, -274.344348649 prod dft-E1), o3 = 1.264095 Ha (E3 δ -0.70:
  -478.574764830 T4b, -479.838859455 prod dft-E3). w = mean over the two waters of the E3 δ
  -0.70 frame (units 49, Zn_D shell; 65, donor) of E(pbe0-d3_tzv2p_admm, 800/60, margin 6,
  `pairlist=full`) - E(pbe-d3_tzv2p, 800/60, margin 6), each water alone, neutral singlet.
  H1 holds for E3 (E3 ADMM energies usable) if |o3 - (2 o1 - 4 w)| <= 0.020 Ha, i.e. w in
  [0.013925, 0.023925] Ha. Allowance 20 mHa: about 3x the δ-range of the E3 offset (6.2
  mHa), for non-additivity; the D3 energy differs between the two levels by 0.7 mHa (E1) and
  1.9 mHa (E3). Both waters reported; the mean decides. Holds: lift the Settings line on E3
  ADMM (doc amendment, owner ok), generate the 24 missing E3 ADMM inputs (placement: ask).
  Fails: inconclusive (non-additivity or a wrong E3 energy); then OT CG on E3 δ -0.70 and,
  once 4699 ends, E3 ΔE ADMM vs full HFX.
- pB-T6 done and read: `e5c0a66` (`cut_waters.py`, host `n12s`, criterion above; tests partb
  25/25, repo 52/52; the changed generator regenerates `prod/admm-E1-pl` identical: 11 inputs,
  4 coords, submit.sh apart from the commit line). Waters cut to
  `runs/phase0/partB/fragments/E3-waters/` (unit 49: frame atoms 392-394, O-H 0.9848, 1.0021
  Å; unit 65: 440-442, O-H 1.0541, 0.9954 Å); job dir `runs/phase0/partB/tests/T6-E3-waters/`.
  4850 pB-T6 submitted 10:44:21 (n12, CPU_IDs 336-351; owner ok), COMPLETED 10:54:05, elapsed
  584 s; 4/4 "SCF run converged", 0 warnings, empty `slurm-4850.err`. Ledger: +1 row, 2.5956
  core-hours.
  - Energies (Ha), PBE-D3/TZV2P and pbe0-ADMM: unit 49 -17.219251983, -17.198774955; unit 65
    -17.214496604, -17.192861557. w49 0.020477, w65 0.021635, mean w 0.021056 Ha.
  - 2 o1 - 4 w = 1.255571 Ha; |o3 - (2 o1 - 4 w)| = 0.008524 Ha <= 0.020. **Holds**: the E3
    failure of pB-T4 item (b) came from the predicted range (electron scaling would give o3
    1.164084 Ha); E3 ADMM energies usable under H1.
- Problems:
  - The 2026-12-17 22:30 work had no journal entry and no end-of-session; `46b4186`,
    `8693594`, `3b55432` are not pushed.
  - Status block still dated 2026-12-16 (stale Now items; lists 4655-4657 as HELD).
  - E3: pB-T4 item (b) open; the rule's next test (OT CG or another aux basis) not run.
  - pB-T5 goal and criterion: TODO(owner).
- Next: propose the E3 path (2-3 lines, owner ok); follow 4697-4699, ledger when they end;
  then read Part B by its rule, claim ID-5; `/end-session` (status block, push).

## 2026-12-17 — neumann — pB-T4 read: H1 rejected as stated (E3 range); pB-T5
- Goal: `/start-session`; owner: "registra. e depois me diga o que mais falta para começarmos
  a rotulagem."
- Done:
  - Morning session (08:06-08:07), no journal entry: `46b4186` (ledger rows 4658, 4670, 4671;
    not pushed); pB-T5 4686 submitted 08:07:42 (n11, `tests/T5-E3-pairlist/` at `46b4186`;
    pbe0-ADMM 800/60, margin 6, `pairlist=full`, E3 δ +0.00 and +0.70; "owner ok" in
    `submitted.log`). Its goal and criterion: TODO(owner).
  - `/start-session` 22:14: clone ahead of `origin` by 1, nothing pulled. Idle-node hook: n09
    128/128 CPUs free; n10, n11, n12 run the other project.
  - 4658 pB-dft-rerun1 COMPLETED (n10, 2026-12-16 11:17:13): 6/6 "SCF run converged"; E1
    revpbe0-ADMM δ -0.50 (`maxscf=300`) still prints the hfx_energy_potential.F:587 warning.
  - 4670 (n09), 4671 (n11) COMPLETED 2026-12-16; 4686 (n11) COMPLETED 2026-12-17 10:01:20.
    Walls: E1 δ -0.70 1673 s, E1 δ -0.50 1711 s, E2 δ -0.70 2369 s (128 ranks, n09); E3 δ
    -0.70 3421 s, δ +0.00 3384 s, δ +0.70 3443 s (96 ranks, n11).
  - Ledger: +1 row, 4686 COMPLETED 182.1067 core-hours.
- Results (pB-T4 by its criterion, journal 2026-12-16; outputs in `runs/phase0/partB/tests/`):
  - (a) E2 and E3 δ -0.70: "SCF run converged", 0 hfx warnings. Holds.
  - (b) E(pbe0-ADMM, `pairlist=full`) - E(PBE/TZV2P, prod output): E1 δ -0.50 0.668935 Ha,
    E2 δ -0.70 0.671220 Ha, both in [0.655, 0.685]; E3 δ -0.70 1.264095 Ha, outside
    [1.10, 1.23]. Fails.
  - (c) E1 δ -0.70 -273.674451105 Ha, 2.4e-10 Ha from 4645. Holds.
  - Verdict: H1 rejected as stated (item b, E3). The rule's next test (OT CG or another aux
    basis) was not run.
  - pB-T5 (descriptive; no criterion found): same difference for E3 δ +0.00 1.259056 Ha and
    δ +0.70 1.265266 Ha (PBE/TZV2P -479.785222186 and -479.743733112 Ha). Range over the
    three E3 frames 6.2 mHa; E1 no-warning range 0.6681-0.6727 Ha (4.6 mHa).
  - Agent's note (after the results; not a test): items a and c and the E1/E2 part of b agree
    with H1; the E3 failure may come from the predicted range (E1 range scaled by valence
    electrons, 212/122) rather than from the energy. These data cannot tell the two apart.
- Decisions: none yet.
- Problems:
  - The morning session left no journal entry; T5's goal, criterion and decision are not
    recorded.

## 2026-12-16 — neumann — Part B hybrids: HFX truncated by the KS pair list; pB-T4 on n09/n11
- Goal: `/start-session`; owner: "ok, cancela o 4647 e desenha o teste do híbrido. Vamos ocupar
  todos os nós vazios, se for possível."
- Done:
  - `/start-session`: in sync with `origin/main` at `51b3a3b`, nothing pulled. Idle-node hook:
    n09 128/128, n11 96/96 CPUs free. The other project's 4651-4654 COMPLETED by 03:17; n12
    now runs its 4661, 4662, with 4663-4669 (labels F2-F8, n12) queued.
  - 4647 pB-dft-E2 (n10): 34/63 ended (all GGA except DZVP δ -0.50, -0.70, aborted on
    2026-12-15); stuck in E2 δ -0.70 pbe0-ADMM since 2026-12-15 18:26: 26 outer iterations,
    RMS gradient ~1e-3, energy down to -279.01 Ha (E1 analog -273.674 Ha; E2 PBE/TZV2P
    -274.337 Ha). Cancelled 08:25:23 after 1-02:28:25 (owner ok); 4658 pB-dft-rerun1 started
    on n10 at 08:25:25.
  - `de3bdf5`: `make_cluster_job.py` option `pairlist=full` (`&QS MIN_PAIR_LIST_RADIUS -1`,
    name `_pl`; keyword checked in this build's `cp2k.psmp --xml`), and host amd on n09 only
    with `--walltime <= 10:00:00`; tests partb 21/21, repo 52/52. The new code regenerates
    the 7 prod dirs identical (471 .inp/.xyz files).
  - pB-T4, at `de3bdf5`, pbe0-ADMM 800/60, margin 6, `pairlist=full`, ATOMIC guess, legacy
    SCF, walltime 10 h: `runs/phase0/partB/tests/T4a-pairlist/` (n09: E1 δ -0.70, E1 δ -0.50,
    E2 δ -0.70, in that order) and `T4b-pairlist/` (n11: E3 δ -0.70). Inputs differ from prod
    only in PROJECT and the MIN_PAIR_LIST_RADIUS line; coordinates identical; `--check` 4/4
    SUCCESS. Submitted 08:32:59 (owner ok): 4670 pB-T4a n09, 4671 pB-T4b n11 (topology check
    passed on n09).
  - Ledger: +1 row, 4647 CANCELLED 3388.6222 core-hours; 8 ended jobs outside the project
    skipped.
  - Glossary: "Pair-list truncation (HFX)".
- Results (diagnosis, from prod outputs; descriptive, no claim):
  - Every failed hybrid prints "WARNING in hfx_energy_potential.F:587 :: The Kohn Sham matrix
    is not 100% occupied. This may result in incorrect Hartree-Fock results. Setting
    MIN_PAIR_LIST_RADIUS to -1 in the QS section ensures a fully occupied KS matrix": E2 δ
    -0.70 (4647), E3 δ -0.70 (4646), pB-T3 (4659). E1 δ -0.70 pbe0-ADMM: 0 warnings. The
    hybrid inputs of E1, E2, E3 differ only in cell edge and coordinates.
  - E1 (4645): 12/27 ADMM outputs carry the warning (δ -0.15, +0.30, ±0.50, all three
    hybrids), including the revpbe0 δ -0.50 abort. pbe0-ADMM minus PBE/TZV2P of the same frame:
    0.6681-0.6727 Ha without the warning; 0.5211 (δ -0.50), 0.6019 (+0.50), 0.6402 (+0.30),
    0.6706 (-0.15) with it. pbe0 ΔE from δ -0.70: -100.33, -35.07, -12.84 kcal/mol where PBE
    gives -6.94, +7.58, +5.79. The warned hybrid energies are not usable.
  - Hypothesis H1 (under test): HFX truncated by the pair list in frames of large extent
    causes both the SCF failures and the wrong energies. GGA levels have no HFX. All 162
    inputs of ref-T, ref-Q and hfx-full have `&HF`.
  - HFX ERI RAM: E1 δ -0.70 (fully occupied KS) 3744 MiB, E1 δ -0.50 3440, E2 δ -0.70 3032 (64
    ranks); E3 δ -0.70 15647 MiB (48 ranks); 4646 batch MaxRSS 82660060K on n11. Hence E3 on
    n11, E1 and E2 on n09.
  - pB-T4 at 08:39 (not read): no warning so far in E1 δ -0.70 and E3 δ -0.70.
- Criterion of pB-T4, fixed in chat before the submission: H1 confirmed if all hold:
  (a) E2 and E3 δ -0.70 converge ("SCF run converged") and print no hfx_eps_warning;
  (b) E(pbe0-ADMM) - E(PBE/TZV2P, same frame, prod output): E2 δ -0.70 and E1 δ -0.50 in
  [0.655, 0.685] Ha; E3 δ -0.70 in [1.10, 1.23] Ha (the E1 no-warning range scaled by valence
  electrons 212/122, ±5%); (c) control: E1 δ -0.70 within 1e-5 Ha of -273.674451105 Ha
  (4645). PBE references: E1 δ -0.50 -274.355409243, E2 δ -0.70 -274.337101808, E3 δ -0.70
  -479.838859455 Ha. Any item fails: H1 rejected; next test OT CG or another aux basis.
- Decisions (owner): cancel 4647; `pairlist=full` option, n09 with walltime <= 10 h, pB-T4
  design and criterion, submit both ("ok, aplica o diff, gera e submete os 2 jobs"). Agent:
  E1 inputs first on n09 so a failing E2 does not hide them. No ADR; if H1 holds, Part B
  Settings get `pairlist=full` for every HFX level (doc amendment, owner ok).
- Problems:
  - 4647 cancelled after 1-02:28:25 (3388.6 core-hours), ~14 h of it on the stuck hybrid.
  - 4658's last input (E1 revpbe0-ADMM δ -0.50, `maxscf=300`) is a warned frame: superseded
    if H1 holds.
  - The n12 chain (4655 held; 4656, 4657) has no `pairlist`: regenerate before release.
  - `ssh n09` refused (publickey); not needed.
- Next: read pB-T4 (4670, 4671) by its criterion. If H1 holds: amend Part B Settings; rerun
  the warned or unrun ADMM inputs (E1 12, E2 27, E3 27, less the 3 of pB-T4) on n09 (<= 10 h
  jobs), n10, n11; regenerate ref-T, ref-Q, hfx-full with `pairlist=full`; cancel and
  resubmit 4655-4657 (ask). Follow 4658.

## 2026-12-15 — neumann — Part B: SCF aborts rerun, n12 chain queued and held, E3 hybrid SCF diverges
- Goal: `/start-session`; owner: "Todas as trajetorias já terminam? Confira! o que ainda falta
  para definirmos o nível teorico para a rotulagem do nosso dataset?" -> follow 4645-4647;
  generate and queue the n12 part of Part B.
- Done:
  - `/start-session`: `git pull --ff-only` brought `0e15a48` (SDumont end-of-session).
    Answer to the owner: the label level is not open; ADR-0102 fixed it (legacy PBE-D3/DZVP,
    650/65 Ry) and the labels are complete; Part B measures its error (claim ID-5).
  - 4645 pB-dft-E1 (n10) FAILED 2026-12-15 05:56:58, exit 1: 59/63 inputs ended, 4 aborted
    with "SCF run NOT converged": DZVP δ -0.15, +0.15, +0.70 (gradient 1.1-3.4e-7 at inner step
    100) and revpbe0-ADMM δ -0.50 (oscillating near 5-7e-7 with DIIS/SD switches until abort).
  - 4647 pB-dft-E2 (n10) running since 05:56: at 10:37, 13/63 ended, 2 aborted the same way
    (DZVP δ -0.50, -0.70), E2 δ +0.30 pbe-d3/TZV2P running.
  - 4646 pB-dft-E3 (n11): 36/36 GGA inputs ended; the first hybrid (pbe0-ADMM δ -0.70) SCF
    diverged from the ATOMIC guess (energy from -470 Ha to between -63 and +21 Ha; PBE/TZV2P
    gives -479.84 Ha). Cancelled 09:24:34 (owner ok); its incomplete .out stays in `dft-E3/`.
  - `a27fd40`: `src/partb/make_cluster_job.py` option `maxscf=<n>` (inner MAX_SCF; outer
    MAX_SCF 200 unchanged) + test; partb tests 17/17.
  - `runs/phase0/partB/prod/rerun-scf1/` at `a27fd40` (n10, 2 days): the 6 aborted inputs with
    `maxscf=300` (E1 DZVP δ -0.15, +0.15, +0.70; E2 DZVP δ -0.70, -0.50; E1 revpbe0-ADMM
    δ -0.50, last); `cp2k.psmp --check` 6/6 SUCCESS.
  - n12 dirs (7 days each, margin 6): `prod/ref-T` (54: MP2 then RPA ccGRB-T, 9 frames x 3
    channels) and `prod/ref-Q` (27: MP2 ccGRB-Q) at `0e15a48`; `prod/hfx-full` (81: full HFX
    pbe0, revpbe0, b3lyp-d3 TZV2P) at `a27fd40`. `--check` 81/81 + 81/81 SUCCESS. Checks: the
    new code regenerates the 7 prod dirs byte-identical (469 files); E1 δ ±0.7 MP2/RPA and
    hfx-full E1 δ -0.70 inputs byte-identical to pB-T2; coordinates equal to the prod dirs
    (sha256).
  - Submitted 09:20:53 (owner ok): 4655 pB-ref-T, 4656 pB-ref-Q (afterany:4655), 4657
    pB-hfx-full (afterany:4656), all n12; 4658 pB-dft-rerun1 n10 (afterany:4647).
    4655 held 09:24:45 (owner ok), so 4656-4657 wait too. Log: `prod/submitted.log`.
  - `fdc7972`: option `restart=<wfn>` (SCF_GUESS RESTART; the wfn is copied into the job dir
    as `guess_<name>`; source path and sha256 in job.json) + tests; partb 19/19, repo 52/52.
  - pB-T3 4659 (n11, `runs/phase0/partB/tests/T3-restart/` at `fdc7972`, `--check` SUCCESS):
    E3 δ -0.70 pbe0-ADMM restarted from the PBE/TZV2P wfn of 4646 (sha256 `ebdf842b...`, full
    value in job.json). Criterion fixed before the run: SCF converges, the restart is read,
    energy near -479.8 Ha. Cancelled 10:37 after 1:07:38 (owner ok).
  - Ledger: +3 rows: 4645 FAILED 2907.9467, 4646 CANCELLED 2513.1200, 4659 CANCELLED
    108.2133 core-hours; 25 ended jobs outside the project skipped (23 + 2).
  - Glossary: "Outer SCF (legacy input)", "Restart guess (Part B)".
- Results:
  - Cause of the aborts (legacy SCF settings, kept in Part B): the OUTER_SCF has no outer
    variables; it restarts the inner loop (MAX_SCF 100, EPS_SCF 1e-7) only while the gradient
    is > 1e-6, so an inner loop that ends with gradient in (1e-7, 1e-6] aborts (qs_scf.F:605).
    GGA inputs almost always needed 2 inner loops: E1 DZVP 80-121 steps, TZV2P 121-141;
    E3 DZVP 116-161, TZV2P 132-155.
  - Mean walls of 4645 on n10 (64 ranks): DZVP 629 s, GGA TZV2P 942 s, ADMM hybrids
    1750-2056 s.
  - pB-T3 fails its criterion: the restart was read ("Density guess: RESTART"; step 1
    -478.548 Ha, gradient 9.4e-4; step 5 1.8e-4), then OT switched DIIS -> SD at step 6 and
    the SCF diverged (step 11: gradient 0.111, -477.80 Ha). The E3 hybrid divergence is not
    caused by the ATOMIC guess.
- Decisions (owner): maxscf diff and the 6 reruns, from ATOMIC rather than from the `.bak-1`
  wfn ("ok, aplica o diff e gera os reruns"); n12 chain ref-T -> ref-Q -> hfx-full plus 4658
  ("ok, submete os 4 jobs ..."); cancel 4646 and hold 4655 ("ok, cancela o 4646 e segura o
  4655"); restart option and T3 ("ok, aplica o diff e gera o T3-restart", "ok, submete o
  pB-T3 no n11"); cancel 4659 ("ok, cancela o 4659 e fecha a sessão"). No ADR.
- Problems:
  - 4645 FAILED (exit 1) and 4647 so far: 6 SCF aborts, cause above. E2 DZVP δ -0.70 is the
    E2 ΔE zero: the E2 DZVP profile is undefined until 4658 ends.
  - E3 pbe0-ADMM δ -0.70 SCF diverges from ATOMIC (4646) and from the PBE wfn (4659). Cause
    open; hypotheses: near-linear dependence of TZV2P in the 60-atom cluster, ADMM, OT DIIS/SD
    with FULL_KINETIC. The E3 HF of MP2 (ref-T, ref-Q) and the E3 full HFX (hfx-full) start
    from ATOMIC and may fail the same way: reason for holding 4655. 27 E3 ADMM inputs not run.
  - `ssh n12` refused (publickey); not needed.
- Next: E3 hybrid SCF test on n11 (overlap condition of TZV2P via `&PRINT &OVERLAP_CONDITION`;
  OT CG with LINESEARCH 2PNT; full HFX on n12 to separate ADMM), criterion fixed before (ask).
  Then regenerate the E3 parts of ref-T/ref-Q/hfx-full if needed, release or resubmit
  4655-4657 (ask), rerun the 27 E3 ADMM inputs. Follow 4647, 4658; new aborts -> `rerun-scf2`.

## 2026-12-14 — sdumont — SDumont clone checked
- Goal: owner: "vamos checar a integraidade do clone!": first session on SDumont, check of
  the new clone against the New clone checklist (CLAUDE.md). Read-only; no job.
- Done:
  - Clone on `sdumont18` at `/prj/acmes/eudes.fileti3/zn-proton`, made before this session;
    `origin` = `git@github-zn-proton:fileti-fileti/zn-proton.git`. HEAD = `origin/main` =
    GitHub `refs/heads/main` (`git ls-remote`) = `cf38510`; tree clean; `git fsck --full`
    no errors.
  - `core.hooksPath` = `.githooks`; `.githooks/pre-commit` executable.
  - `data`, `runs`, `logs` -> `/scratch/acmes/eudes.fileti3/projects/zn-proton-store/`
    `{data,runs,logs}` (empty dirs); ignored by `.gitignore` (`/data`, `/runs`, `/logs`).
  - Tests 52/52 OK with `/usr/bin/python3` 3.6.8 and with the `mace_env` python3 3.10.20;
    tree clean afterwards (only ignored `__pycache__`).
  - `scripts/machine_config.py`: `detect` -> `sdumont`; `validate` OK for neumann and sdumont.
  - `register_result.py --check`: partb-tests 101, phase0-q0a-audit 17, umbrella-timing 7
    files, all OK.
  - Cost: `cost_ledger.py add --since 2026-11-18` (first journal date): 0 rows (no project job
    on SDumont), 58 ended jobs outside the project skipped. No ledger file is written for 0
    rows, so the next `add` on SDumont still needs `--since`.
- Results: none.
- Decisions: none.
- Problems: none in the clone. Noted: the SDumont interactive shell has `mace_env` active
  (`python3` = 3.10.20 from the env; `/usr/bin/python3` = 3.6.8); scripts do not rely on
  it. `configs/machines/sdumont.yaml` still has `unknown` for `cost.unit`, `storage.purge`,
  `modules.*` and `python.conda_sh`; no `envs/sdumont.environment.yml` yet.
- Next: neumann: as in the entry below (4645-4647; n12 part of Part B). SDumont: fill the
  `sdumont.yaml` unknowns and record the env before the first job there.

## 2026-12-14 — neumann — Part B tests registered (proposal D, T2b included)
- Goal: owner's answer to the last open point of proposal D: "sim, inclui o T2b no registro".
- Done:
  - `fee2063`: `src/partb/read_tests.py` + test (4 cases: ended, abort, incomplete, not_run;
    NOT converged; refusal to overwrite); partb tests 16/16, repo tests 52/52.
  - `read_tests.py` at `fee2063` on T1, T1-mp2diag, T2, T2b: `summary.tsv` per dir; T1 2 ended,
    T1-mp2diag 4 ended, T2 52 ended, T2b 8 ended + 2 abort + 1 incomplete + 1 not_run.
    Cross-check against the journal (energies from the summaries, 627.5094740631 kcal/mol per
    hartree): E1 ΔE pbe-d3_tzv2p 800/60 7.8950, mp2 5.0671, rpa 4.5736, T2b 600/40 m4 7.6863,
    1000/80 m10 7.9004; walls of T1 259/409 s and T1d 88/1165/106/1183 s; T2b tight grids 576,
    625, 675 points: all as recorded on 2026-12-12/13.
  - Registered `results/partb-tests/` (101 files: summaries, 70 inputs, job.json, logs,
    slurm .err, submit.sh, coords, the T1d `make_inputs.py`); `--check` OK. The .out files
    stay in `runs/phase0/partB/tests/`, pinned by `out_sha256` in the summaries.
- Results: none new (benchmarks already read by their rules, journal 2026-12-12/13).
- Decisions: owner: pB-T2b registered with T1, T1d, T2 ("sim, inclui o T2b no registro").
  Agent: one result for the four tests; submit.sh, coords and `make_inputs.py` added to the
  files of proposal D (small; they make the inputs reproducible).
- Problems: none.
- Next: as in the entry below (4645-4647; n12 part of Part B).

## 2026-12-14 — neumann — Part B settings fixed without new tests; DFT production on n10/n11 (4645-4647)
- Goal: `/start-session`; owner: "acho que estamos nos dispersando. sao testes demais.
  precisamos ser objetivos e o que já temos já dá pra termos uma definicao. Vamos focar!" ->
  fix the Part B settings from the tests already run and start production.
- Done:
  - `/start-session`: in sync with `origin/main` at `2f2a7f9`, tree clean, nothing pulled.
    Idle-node hook: n09 128/128, n10 128/128, n11 96/96 CPUs free; n12 448/448 allocated by
    the other project (4640, 4642-4644 of this user; not touched).
  - Part B test inventory for the owner (sacct and run dirs): pB-T1 4621 2/2 ended (MP2 energy
    broken, ERI_METHOD OS); pB-T1d 4623 4/4 ended; pB-T2 4624 52/52 ended, SCF converged, no
    ABORT; pB-T2b 4625 8/12 ended, E2 tight δ ±0.7 ABORT (wavelet), E3 tight δ -0.7 diverged
    (int32 overflow; cancelled), E3 tight δ +0.7 never ran.
  - `2729e5b`: Part B amended 2026-12-14 (Settings subsection; r2SCAN-D3 dropped; RPA
    cross-check at ccGRB-T against MP2 at ccGRB-T; limits: settings checked on E1 only);
    claim ID-4 withdrawn, ID-5 added with the amended rule (the pB-T2 E1 δ ±0.7 energies,
    seen before the amendment, recorded in the doc and in ID-5).
  - `f75e0a2`: `make_cluster_job.py --host amd --nodelist n10|n11`, layout of
    `make_label_jobs.py` (one rank per physical core, `--exclusive`, `taskset`); full HFX,
    HF, MP2, RPA and n09 refused on amd. Checks: partb tests 12/12 (2 new); n12 output
    byte-identical to the previous code for the 55 files of the pB-T2 calcs, `submit.sh`
    equal to the T2 run dir's (commit line aside); repo tests 52/52.
  - Part B DFT production generated at `f75e0a2`, `runs/phase0/partB/prod/dft-E{1,2,3}`:
    pbe-d3_dzvp 650/65; pbe, revpbe, blyp -d3_tzv2p and pbe0, revpbe0, b3lyp -d3_tzv2p_admm
    800/60; margin 6 Å; 9 frames each, level by level; 63 inputs per channel; edges E1 22.0,
    E2 24.5, E3 27.0 Å. Checks: `cp2k.psmp --check` 189/189 SUCCESS; the 8 inputs also in
    T1/T2 identical except PROJECT; coord sha256 of E1 δ ±0.7 = T2's, E3 δ -0.7 = T2b's.
  - Submitted 07:13 (`runs/phase0/partB/prod/submitted.log`): 4645 pB-dft-E1 n10 (64 ranks),
    4646 pB-dft-E3 n11 (48 ranks), 4647 pB-dft-E2 n10 (afterany:4645). Pinning check passed;
    first input (DZVP δ -0.7) in SCF on both at session end.
  - Ledger: 0 rows added (no project job ended); 20 ended jobs outside the project skipped.
- Results: none (no production input ended). Memory read from pB-T2 outputs (E1, 112 ranks),
  basis of the host split: full-HFX ERIs 146397 MiB in RAM, peak 2319-2331 MiB/rank; ADMM
  ERIs 3208 MiB, peak 1055-1062 MiB/rank; GGA peak 779-782 MiB/rank.
- Decisions (owner, 2026-12-14):
  - "ok, aprovado" to items 1-5: (1) every cluster level at 800/60 Ry, margin 6 Å (DZVP
    650/65, margin 6), MP2/RPA RI_AUX LARGE, WFC_GPW defaults, RPA quadrature 12; (2) r2SCAN-D3
    dropped; (3) RPA at ccGRB-T only, compared with MP2 at ccGRB-T; (4) no pB-T2c: the first
    ccGRB-Q inputs (E1) test feasibility; (5) no generator grid check (proposal B). Replaces
    proposals A, B, C and the "new test" outcome of the pB-T2b rule. Why: largest convergence
    error seen 0.21 kcal/mol against the 2.0 tolerance; accepted risk: not verified on E2/E3.
  - "ok, aplica e commita" (doc diff, ID-4 -> ID-5 included); "ok, aplica, commita e gera os
    3 jobs" (generator diff); "ok, submete os 3 jobs".
  - Agent: full HFX (3 levels, 81 inputs) goes to n12 with MP2/RPA (E1 ERIs 146397 MiB; AMD
    nodes 106-119 GB); E3 on n11 (most memory per rank), E1 then E2 on n10; 7-day walltime.
  - Proposal D (registration of the tests): kept, not started; T2b in it still open.
- Problems:
  - Agent: first draft of the amd pinning line had `{{ }}` (ENV passed as a format value);
    caught by the new test before the commit.
  - Agent: a draft Settings bullet called CUTOFF and margin generator defaults (they are
    explicit per call); fixed before the diff was shown.
- Next:
  - First inputs of 4645/4646: wall time and peak memory per rank; estimate the batch.
  - n12 part (full HFX x 3, MP2 ccGRB-T/Q, RPA ccGRB-T, 27 frames): generate and `--check`;
    submit when n12 is free (ask).
  - Registration (proposal D).

## 2026-12-13 — neumann — pB-T2 read; pB-T2b fails on E1; 4625 cancelled; wavelet grid limits
- Goal: `/start-session`; free n12 for another project's urgent jobs (owner); read pB-T2 by its
  rule, read E1 of pB-T2b, redesign the E2/E3 tight reference (owner: "ok, para 1, 2 e 3!").
- Done:
  - `/start-session`: in sync with `origin/main` at `de7b943`, tree clean. Idle-node hook: n12
    96/448 CPUs free (mixed). 4624 COMPLETED 04:54:00; 4625 RUNNING 16:22:51.
  - 4625 cancelled by the agent at 09:52:09 (owner's request, below): its E3 tight δ -0.7 was
    diverging (Problems). n12 idle 0/448 after it; 4626 (outside the project) had ended by itself
    at 09:51:58, not touched. 4618-4620 (outside the project, n09-n11) not touched.
  - Ledger: 2 rows added (4624 4055.8311 core-hours, 4625 3689.3422 core-hours); 2 ended jobs
    outside the project skipped.
  - pB-T2 read (script in the session scratchpad, not in the repo: last `ENERGY| Total
    FORCE_EVAL` line, 627.5094740631 kcal/mol per hartree): 52/52 inputs PROGRAM ENDED, SCF
    converged, no "NOT converged", no ABORT. RPA total = EXX + RPA correlation (checked in output).
  - RI check: AUTO_BASIS RI_AUX SMALL and MEDIUM give the same RI basis in this build (C 102,
    O 103, N 102, H 35 spherical functions; LARGE 113, 114, 113, 44) and the same energy.
  - Wavelet solver source read: `/opt/ohpc/pub/apps/cp2k/2023.2/src/pw/ps_wavelet_*.F`, compared
    with v2024.1 from GitHub (`ps_wavelet_util.F`, `_kernel.F`, `_fft3d.F`: only 2 comment lines
    differ each). Scratchpad model (CP2K grid choice = smallest 2,3,5-smooth n ≥ L[bohr]·
    sqrt(CUTOFF[Ry])/π, fitted; `fourier_dim`, `F_FFT_dimensions`, Free_Kernel bounds, int32
    product) reproduces all 15 (edge, CUTOFF) cases run so far in T1, T1-mp2diag, T2, T2b
    (13 ok, the 625 abort, the 675 divergence).
  - No result registered: what to register waits for the owner (proposal D below).
- Results (benchmarks, not registered; numbers from the run dirs, read by the agent):
  - pB-T2, ΔE = E(δ +0.7) - E(δ -0.7) of E1, kcal/mol, by the pB-T2 rule (journal 2026-12-12):
    A CUTOFF (REL 60) 400 8.0945, 600 7.8831, 800 7.8950, 1000 7.8980 -> 600; REL (800) 40
    7.8948, 60 7.8950, 80 7.8950 -> 40; B margin (800/60) 4 Å 7.9002, 6 7.8950, 8 7.8625, 10
    7.9027 -> 4 Å; C HF MGRID 600-1200 6.9238 -> 600; D MP2 WFC_GPW default 5.0671, 450/50
    5.0671, 600/50 5.0670 -> default; RI S 5.0699, M 5.0699, L 5.0671 -> S = M (tie); margin
    6 5.0671, 8 5.0673 -> 6 Å; E RPA quadrature 8 4.7048, 12 4.5736, 16 4.5737 -> 12. Every
    series converged (next-to-tightest within 0.1). RPA MGRID, margin and RI not tested.
  - pB-T2 cost per input (wall s): MP2 default 1484/1501, w600-50 10028/10050 (8240 MiB/rank),
    m8 2473/2491 (5028 MiB/rank); F (δ -0.7): GGA 320-321, ADMM 581-583, full HFX 1742-1753.
  - pB-T2b E1: ΔE(600/40, margin 4) 7.6863, ΔE(1000/80, margin 10) 7.9004; d_E1 = 0.214 > 0.1
    -> by the pB-T2b rule the choices fail and a new test is proposed. E2 and E3 ΔE not read.
  - Wavelet solver, free BC, cubic grid of n points (`ps_wavelet_util.F`, `_kernel.F`):
    (i) abort when 2n is not a `fourier_dim` length and the rank count is high (625: 2n 1250 ->
    1280; rank 1's kernel slab starts at i03 = 12 - 640 = -628 < -625); (ii) silent wrong
    Hartree energy when n1·n2·n3 > 2^31 - 1 (`scal = hgrid**3/REAL(n1*n2*n3, KIND=dp)`, int32
    product; line 178). At CUTOFF 1000, 112 ranks, safe edges are ≤ 31.5 Å and 33.0-33.5 Å;
    ≥ 34.0 Å overflows at any rank count.
- Decisions:
  - Owner: "precisamos liberar a n12 para outros calculos urgentes de outro projeto. Se houver
    jobs que possam ser cancelados por estarem divergindo; ou se tiver calculos que ainda vao
    demorar muito, o melhor seria tira-los da fila." -> 4625 cancelled.
  - Owner: "ok, para 1, 2 e 3!" (read pB-T2; read E1 of pB-T2b; redesign the E2/E3 tight reference).
  - Agent: E2/E3 ΔE of pB-T2b left unread (the verdict is fixed by E1).
  - Proposed, owner's ok pending (all before any new run):
    A. MP2: MGRID 600/60, margin 6 Å, WFC_GPW default, RI MEDIUM (tie-break of S = M: S and M may
       differ at ccGRB-Q); RPA: quadrature 12, rest at the tested base 800/60, margin 6, RI LARGE;
       a "Settings" subsection in Part B of `docs/phase0-event-audit.md`.
    B. Generator defaults unchanged (options explicit per `--calc`); add a check that refuses a
       grid that the model says aborts or overflows for the job's rank count (replaces the
       "setup check with 112 ranks" Later task). Diff shown before editing.
    C. pB-T2d, replaces T2b2: tight reference 1000/80 at edge 30.0 Å for all channels (576
       points, the E1 tight grid that converged; margins E1 10.1, E2 8.8, E3 7.5 Å; E1 pair
       reused from T2b); candidates 600/60 m4, 800/40 m4, 800/60 m4 on E1-E3 δ ±0.7; rule:
       the candidate with the lowest summed wall time of its 6 inputs among those with d_c ≤
       0.1 kcal/mol for E1, E2 and E3 becomes the TZV2P default; none -> a new test. 22 inputs;
       agent estimate (not measured) about 4-5 h on one socket. Candidates chosen knowing the E1
       values of T2 and T2b.
    D. Registration: `src/partb/read_tests.py` (+ test) writes `summary.tsv` per test dir
       (energy, SCF, wall, memory, grid, sha256 of each .out); register summary, inputs, job.json,
       commit_at_start.txt, slurm .err of T1, T1-mp2diag, T2 (and T2b); the .out (about 21 MB,
       two over 1 MiB) stay in `runs/`, pinned by sha256.
- Problems:
  - 4625, `E3_d-0.70_pbe-d3_tzv2p_c1000-80_m10` (35.0 Å, 675 points): SCF diverged from step 1
    (-1429.5 Ha; -479.84 Ha converged at 600/40), 34 outer SCF loops, RMS gradient about 1.2,
    from 18:29:40 to the cancel. Root cause: int32 overflow, n1·n2·n3 = 1350·1350·1440 =
    2,624,400,000. The setup passed, so the 2026-12-12 note was right but not enough; the
    T2b2 proposal (E2 at 35.0 Å) would have hit the same overflow: withdrawn.
  - Agent: the 2026-12-12 estimate "4625 about 4 h" was wrong (E3 tight never converged).
- Next:
  - Owner: ok or not for A, B, C, D (and T2b in D).
  - With A ok: Part B doc Settings (diff first); with B: generator check (diff first, tests).
  - When n12 or another CP2K node is free: pB-T2d (C), then pB-T2c at the A settings.

## 2026-12-12 — neumann — pB-T2b: E2 tight reference aborted (wavelet grid)
- Goal: second `/end-session` of the day (after `a87fbc4`).
- Done:
  - Ledger: 0 rows added (4624, 4625 running); 1 ended job outside the project skipped.
  - 4625 at 18:30: E1 and E2 chosen and E1 tight ended exit 0 (6 inputs), E3 chosen ended exit
    0 (2); E2 tight (2) exit 1; E3 tight δ -0.7 started 18:29:40 and passed the solver setup
    (SCF WAVEFUNCTION OPTIMIZATION reached). No pB-T2b ΔE read yet.
- Results: none (no job ended).
- Decisions: none yet; proposal below waits for the owner.
- Problems:
  - 4625, `E2_d-0.70_pbe-d3_tzv2p_c1000-80_m10` and `E2_d+0.70_...` exit 1 after 16-17 s:
    "[ABORT] Index out of range in wavelet solver. Try decreasing the number of MPI
    processors, or adjust the PW_CUTOFF or cell size so that 2*(number of RS grid points)
    matches the allowed FFT dimensions (see ps_wavelet_fft3d.F) exactly."
    (ps_wavelet_kernel.F:996, in RS_z_slice_distribution). Finest grid 625 points per axis
    (edge 32.5 Å, CUTOFF 1000). With 112 MPI ranks the same solver took 576 points (E1 tight,
    30.0 Å) and 675 (E3 tight, 35.0 Å). Root cause: the wavelet solver rejects that grid with
    112 ranks; `cp2k.psmp --check` does not build the solver, so the check did not catch it.
  - Proposed fix (owner's ok pending; before any pB-T2b ΔE is seen): E2 tight reference at
    margin 11.25 Å, edge 35.0 Å at 1000/80, the grid that passed for E3; 2 inputs in a new
    dir `tests/T2b2`, submitted with `--dependency=afterany:4625`. The pB-T2b rule is unchanged
    except that E2's tight reference is this one (margin ≥ 10 Å, still tighter than every value
    tested).
- Next:
  - Owner: ok or not for the E2 fix above.
  - Before Part B: a setup check with 112 ranks for every (channel, level settings) cell, not
    only `--check`.
  - As in the entry below (4625, 4624, registration, pB-T2c).

## 2026-12-12 — neumann — pB-T2 partial reading; pB-T2b submitted (4625); pB-T2c approved
- Goal: `/start-session`; a first look at the running pB-T2 4624 (owner asked); prepare and
  submit the Part B tests still needed (owner).
- Done:
  - `/start-session`: in sync with `origin/main` at `faf0bc4`, tree clean, no mismatches.
    Idle-node hook: n12 224/448 CPUs free (mixed); n01-n08 idle (no CP2K, owner-reported).
    Outside the project: 4618-4620 still RUNNING (41 h); 4622 (400k-1-4) COMPLETED on n12.
  - pB-T2 4624 read at ~17:00 (script in the session scratchpad, not in the repo: ΔE from the
    last `ENERGY| Total FORCE_EVAL` line, wall from PROGRAM STARTED/ENDED): 36/52 inputs ended,
    all exit 0, SCF converged, no ABORT; series A, B, C, F complete, D only the default pair,
    E none. MP2 wgpw 450/50: wall 2380 s and 2404 s (default pair: 1487 s, 1504 s).
  - Peak memory per rank (`MEMORY| Estimated peak process memory`, E1 δ -0.7, MiB):
    PBE-D3/TZV2P 779 (margin 6) and 1135 (margin 10); PBE0 full HFX 2328, ADMM 1059;
    HF/ccGRB-T 1806; RI-MP2/ccGRB-T 3361.
  - MP2/ccGRB-T timing report (E1 δ -0.7): CP2K 1481.6 s, mp2_main 1100.7 s, of which
    get_2c_integrals 548.3 s and mp2_ri_gpw_compute_in_loop 538.1 s.
  - Spherical basis functions (BASIS_ccGRB_UZH of the module; E1/T equals CP2K's 792):
    E1 T 792, Q 1541; E3 T 1356, Q 2626. Clusters: E1 and E2 36 atoms, E3 60 atoms (2 Zn),
    all charge 0, all 9 grid frames present.
  - pB-T2b inputs in `runs/phase0/partB/tests/T2b/` at `faf0bc4` (generator unchanged since
    `d5056d8`): PBE-D3/TZV2P, δ -0.7 and +0.7 of E1, E2, E3, the pB-T2 choices 600/40 with
    margin 4 Å (edges 18.0, 20.5, 23.0 Å) and the tight reference 1000/80 with margin 10 Å
    (edges 30.0, 32.5, 35.0 Å); 12 inputs; `cp2k.psmp --check` 12/12 SUCCESS; E1 coordinates
    equal to T2's (sha256 `18e44b06110e9ac9...`, `780d5ea30772170c...`); diff against the T2
    margin-4 input: PROJECT, CUTOFF, REL_CUTOFF only.
  - pB-T2b 4625 submitted 17:23:57 on n12 (112 MPI x 2 OpenMP, --mem=0, 2-day wall time),
    CPU_IDs 224-447 (4624: 0-223); n12 FreeMem 1379285 MiB after the start. At 18:10: 5 of
    12 inputs ended, exit 0.
  - Ledger: 0 rows added (4624, 4625 running); 1 ended job outside the project skipped.
  - Glossary: tight reference.
- Results (pB-T2, preliminary, not registered; complete series read by the pB-T2 rule; the
  final reading takes the numbers again from the run dir when 4624 ends). ΔE of E1, kcal/mol:
  - CUTOFF at REL 60: 400 8.0945, 600 7.8831, 800 7.8950, 1000 7.8980 -> 600 (converged).
  - REL_CUTOFF at 800: 40 7.8948, 60 7.8950, 80 7.8950 -> 40.
  - Margin at 800/60: 4 Å 7.9002, 6 Å 7.8950, 8 Å 7.8625, 10 Å 7.9027 -> 4 Å (not monotonic;
    spread 0.040, inside 0.1; wavelet Poisson solver).
  - HF/ccGRB-T MGRID 600, 800, 1000, 1200: 6.9238 for all -> 600.
  - RI-MP2/ccGRB-T default: 5.0671 (series incomplete). F (δ -0.7 only, no ΔE): wall about
    5.3 min GGA, 9.7 min ADMM hybrids, 29 min full HFX.
- Decisions (owner, 2026-12-12):
  - "sim, vamos preparar e submeter todos os testes necessários": pB-T2b designed by the agent
    and submitted (4625).
  - pB-T2b reading rule (benchmark, fixed before the run): per channel c, d_c = |ΔE_c(600/40,
    margin 4) - ΔE_c(1000/80, margin 10)|, ΔE = E(δ +0.7) - E(δ -0.7); if d_c ≤ 0.1 kcal/mol
    for E1, E2 and E3, CUTOFF 600, REL_CUTOFF 40 and margin 4 Å become the TZV2P defaults of
    every channel; otherwise a new test is proposed (no choice by eye).
  - "aprovado": pB-T2c, to submit when 4624 ends and pB-T2 is read, at the MP2/RPA settings the
    pB-T2 rule chooses: E1 ccGRB-Q MP2 and RPA δ ±0.7 (4); E3 ccGRB-T MP2 and RPA δ -0.7 (2);
    E3 ccGRB-Q MP2 δ -0.7 (1, feasibility); time and memory recorded; whole n12 or one input
    per socket.
  - Agent: the ADMM vs full HFX δ +0.7 check (proposed earlier this session) dropped: Part B
    runs every hybrid with full HFX and with ADMM as separate levels against the reference.
    Second job on the free socket of n12: Slurm does not count memory there (AllocMem 0); the
    peak memories above add up well below RealMemory 1547086 MiB.
  - Agent estimates (from the T2 timings and basis counts, not measured): 4625 about 4 h;
    4624 ends 2026-12-13 about 01-04 h; pB-T2c 12-20 h with one input per socket; Part B
    production about 5-8 days of n12, dominated by ccGRB-Q on E3 (pB-T2c replaces this).
    The basis of the RPA cross-check is not written in the Part B doc (open; after pB-T2c).
- Problems:
  - None from jobs. Agent: the ADMM vs full HFX check was first proposed as missing; it was
    redundant (see Decisions).
- Next:
  - 4625 ends: ledger; read by the pB-T2b rule.
  - 4624 ends: ledger; read D and E by the pB-T2 rule (A, B, C again from the run dir); settings
    into the generator defaults and the Part B doc; register pB-T1, pB-T1d and pB-T2 together
    (pB-T2b with them if the owner agrees).
  - pB-T2c: generate, `--check`, submit (approved). Then Part B on the 27 frames x levels;
    claim ID-4.

## 2026-12-12 — neumann — pB-T2 designed and submitted (4624); generator options
- Goal: status of the calculations; which Part B level tests are done; propose, prepare and
  submit pB-T2 (first Now task).
- Done:
  - Start: session opened without `/start-session` (facts by hand: squeue, sacct, journal).
    `origin/main` at `47d0e19`: `b69bdce` and `e8c4eed` had not been pushed.
  - Queue at start: no project job running; last one pB-T1d 4623 COMPLETED. Outside the
    project: 4618-4620 (seed-1-1, -1-4, -1-8; `~/dmim-proton-store/runs/phase0b-seeds/`)
    RUNNING since 2026-12-10 23:35 on n10, n09, n11; 4619 on n09 past the owner-reported
    11-13 h kill (outputs not read: outside the repo). Idle-node hook: n12 448/448 idle.
  - Part B inventory (owner asked): run so far only E1 δ = -0.7, PBE-D3/DZVP (pB-T1) and
    RI-MP2/ccGRB-T with OS (pB-T1) and GPW (pB-T1d); the other levels never run; r2SCAN-D3 not
    made; periodic layer has no generator.
  - Headnode D3 probe (serial, water, PBE/DZVP, scratch dir, no Slurm): REFERENCE_FUNCTIONAL
    PBE, revPBE, BLYP, PBE0, revPBE0, B3LYP all resolve (rc 0, zero damping).
  - `d5056d8`: `make_cluster_job.py` optional 6th `--calc` field (margin, ri, wgpw, quad),
    edge per (channel, margin), levels `hf_ccgrb-t/q`, input names carry REL_CUTOFF. Checks:
    10 tests pass (new tests on the old code: 3 failures, 2 errors); the 84 inputs of the 14
    levels x E1-E3 x δ ±0.7 equal the old code's except the PROJECT line (coords and
    `submit.sh` equal except input names); `cp2k.psmp --check` SUCCESS on 5 option variants;
    repo tests 52 OK.
  - pB-T2 inputs in `runs/phase0/partB/tests/T2/` at `d5056d8`, E1 δ -0.7 and +0.7, in this
    order: A PBE-D3/TZV2P CUTOFF 400/600/800/1000 (REL 60) and REL 40/80 at 800 (12);
    B the same at 800/60 with margin 4/8/10 Å (6; edges 18/26/30 Å, default 6 Å -> 22 Å);
    F revPBE, BLYP, PBE0, revPBE0, B3LYP at 800/60, hybrids full HFX and ADMM, δ -0.7 only (8);
    C HF/ccGRB-T MGRID 600/800/1000/1200 (REL 60) (8); D RI-MP2/ccGRB-T 800/60: default
    (RI LARGE, WFC_GPW defaults), wgpw 450/50 and 600/50, ri SMALL and MEDIUM, margin 8 (12);
    E RPA@PBE/ccGRB-T 800/60, quadrature 8/12/16 (6). 52 inputs; `cp2k.psmp --check` 52/52
    SUCCESS; `coord_E1_d-0.70.xyz` sha256 starts `18e44b06110e9ac9`, as T1's.
  - pB-T2 4624 submitted 10:47:37 on n12 (112 MPI x 2 OpenMP, --mem=0, 2-day wall time),
    RUNNING; first input started 10:47:39.
  - Ledger: 0 rows added (4624 running); 1 ended job outside the project skipped.
  - Glossary: AUTO_BASIS RI_AUX; cluster margin.
- Results (headnode D3 probe, not registered; values printed by CP2K, not checked against
  the original D3 table): s6 = 1.0000 for all; sr6 / s8: PBE 1.2170 / 0.7220, revPBE
  0.9230 / 1.0100, BLYP 1.0940 / 1.6820, PBE0 1.2870 / 0.9280, revPBE0 0.9490 / 0.7920,
  B3LYP 1.2610 / 1.7030.
- Decisions (owner, 2026-12-12):
  - "sim, monte a proposta"; "siga" (pB-T2 design, 52 inputs, criterion below; generator
    diff; headnode D3 probe); "aplica o diff e faça o commit"; "submete" (pB-T2 on n12).
  - pB-T2 reading rule (benchmark, fixed before the run): per parameter, the chosen value is
    the cheapest whose ΔE = E(δ +0.7) - E(δ -0.7) of E1 lies within 0.1 kcal/mol of the ΔE at
    the tightest value tested; if the next-to-tightest value is already off by more than
    0.1, the series is not converged and is extended in a new job. Each level is converged
    against itself, never by agreement with the reference.
  - Agent choices: PBE-D3/DZVP stays at the label settings 650/65 (only the margin is chosen
    for it); HF-only level for the MGRID of the HF part; base of the MP2/RPA series RI LARGE,
    WFC_GPW defaults; inputs from cheap to expensive; one job. Proposed for later (own ok):
    pB-T2b, ccGRB-Q MP2 and RPA time and memory (E1) and E3 ccGRB-T time and memory, at the
    T2 settings. Not tested: the margin for ccGRB-Q.
- Problems:
  - `b69bdce` and `e8c4eed` were not pushed at the previous end-of-session (cause unknown).
  - Agent: a scratch test used a wrong replace string (the PROJECT line has no "."); test
    fixed, generator unchanged. A compound command with `rm -rf` denied by the settings;
    redone in new scratch dirs.
- Next:
  - When 4624 ends: ledger; read pB-T2 by the rule above; chosen settings into the generator
    defaults and the Part B section of `docs/phase0-event-audit.md`; register pB-T1, pB-T1d
    and pB-T2 together.
  - Propose pB-T2b (above); then Part B on the 27 frames x levels; claim ID-4.

## 2026-12-12 — neumann — pB-T1d: ERI_METHOD OS breaks RI-MP2; generator moved to GPW
- Goal: find why the pB-T1 RI-MP2 energy is broken (first Now task).
- Done:
  - Start: in sync with `origin`, nothing pulled. Owner asked if all frames are labelled:
    label maps re-read, `umbrella-v1` 960 rows, `umbrella-v1b` 60, frames unique, no empty
    job ID.
  - pB-T1d inputs in `runs/phase0/partB/tests/T1-mp2diag/` by `make_inputs.py` (kept in the
    run dir, not in git) at `47d0e19`: the T1 MP2 input in 4 variants, ERI_METHOD OS | GPW x
    SCF OT | diagonalization (ADDED_MOS -1); all 4 restart from a copy of the T1 HF wavefunction
    and print the overlap condition number and the MO eigenvalues. Checks: `cp2k.psmp --check`
    4/4 SUCCESS; wfn and coord sha256 equal to T1's; `submit.sh` as T1's except name, 4 h
    wall time, commit and inputs.
  - pB-T1d 4623 submitted 05:56:13 on n12 (112 MPI x 2 OpenMP, --mem=0), the 4 variants in
    sequence; COMPLETED 06:38:37, exit 0:0, 00:42:24; ledger +1 row (158.2933 core-h). Wall:
    os_ot 88 s, gpw_ot 1165 s, os_diag 106 s, gpw_diag 1183 s; 0 warnings in each.
  - Headnode probes (serial, scratch dir, no Slurm): Zn atom HF + RI-MP2 with OS, ccGRB-T,
    AUTO_BASIS RI_AUX SMALL, MEDIUM, LARGE: MP2 Exchange 2.73e9 in all three; the Zn RI basis
    reaches i (l = 6) at every level and also with ccGRB-D; Zn ccGRB-D with OS: segfault (rc
    139) in the MP2 part. Water, ccGRB-T, OS (RI basis up to h for O, g for H): MP2 Exchange
    511428674.05 and `****` (clean rerun `h2oT_os2`).
  - Fix `b69bdce`: `make_cluster_job.py` MP2 and RPA levels use ERI_METHOD GPW (explicit:
    DEFAULT is OS for RPA on molecules); test updated (negative control: 2 failures on the
    old code). The new code's T1 MP2 input differs from T1's only in the ERI_METHOD line.
  - Glossary: ERI_METHOD GPW / OS.
- Results (pB-T1d, E1 δ = -0.7 cluster, ccGRB-T, RI_AUX LARGE; not registered):
  - OS broken with OT and with diagonalization (MP2 Exchange 8273589402.4 and
    8273589488.2, `****` for Coulomb and total); GPW finite with both: E(2) -3.93730271640
    (OT) and -3.93730264282 Ha (diag), difference 7.4e-8 Ha; E(2) = 2 x Coulomb + Exchange
    holds (-2.93186461219416, 1.92642650798803).
  - HF: -267.69727943595 (OT) and -267.69727943620 Ha (diag); T1: -267.6972794358.
    HOMO -0.369807, LUMO +0.034537 Ha. Overlap: smallest eigenvalue 1.130e-3, 2-norm condition
    number 6.462e3 (no severe linear dependence).
  - MP2 step: OS about 22 s, GPW about 1100 s, on 224 cores.
  - Cause: ERI_METHOD OS in this build (cp2k 2024.1 spack, lmax=5; libint 2.6.0
    `cp2k-lmax-5`). The agent's hypothesis that the Zn i functions (l = 6 > lmax) cause it is
    refuted by the water probe (RI l <= 5, still broken). Deeper cause not established.
- Decisions (owner, 2026-12-12):
  - "ok, pode preparar os inputs do diagnóstico MP2"; "Submete o job pB-T1d (as 4 variantes
    do MP2 em sequência) no n12."; "ok, sigamos com sua proposta" (OS -> GPW diff; test (b)).
  - At /end-session: pB-T1d not registered now, register with pB-T2; apply and commit the
    OS -> GPW diff.
  - Agent choices: restart from the T1 HF wavefunction; GPW written explicitly; WFC_GPW at its
    defaults (CUTOFF 300, REL_CUTOFF 50) until T2; variants in sequence; test (b) (OS with the
    Zn RI basis limited to l <= 5) dropped: AUTO_BASIS cannot do it, and the water probe
    refuted its premise.
- Problems:
  - ERI_METHOD OS: RI-MP2 energy broken (above); no CP2K warning, exit 0.
  - Agent: proposed running 2 variants in parallel to fill n12; withdrawn before submission
    (two mpirun in one job bind the same cores; two --mem=0 jobs block each other).
  - Agent: headnode GPW probes used an 8 Å cell (CP2K: "Density non-zero on the edges of the
    unit cell: wrong results in WAVELET solver"); not used, loop stopped. The loop was still
    alive when the water OS probe was rerun by hand: both wrote `h2oT_os.out`; rerun clean as
    `h2oT_os2`.
  - Agent: `module load cp2k/...` in the agent's shell does not put `cp2k.psmp` on PATH; the
    module's bin and lib64 paths were set explicitly (`--xml`, `--check`, probes).
  - Agent: `make_inputs.py` first failed (`runs/` is a symlink out of the repo; git run from
    the repo root instead); a scratch diff script had a wrong search string (aborted, redone);
    `rm -rf` denied by the settings (redone without it).
- Next:
  - Propose pB-T2: convergence of ΔE(δ -0.7 -> +0.7) in E1 for cutoff, vacuum, RI size, RPA
    quadrature and now the WFC_GPW cutoff; ccGRB-Q time with GPW; the D3 names of PBE0, BLYP,
    B3LYP. Cost reference: GPW MP2 step about 1100 s per frame at ccGRB-T on 224 cores.
  - Register pB-T1 and pB-T1d with pB-T2; then Part B on the 27 frames; claim ID-4.

## 2026-12-11 — neumann — Labels complete; Part B amended (2 kcal/mol, E1-E3); frames, clusters, pB-T1
- Goal: check the 16 label jobs, ledger, frame -> job map; then (owner) confirm the label
  level before training: Part B first.
- Done:
  - `check_labels.py` on 4602-4617: 16 PASS, 0 FAIL (no "SCF run NOT converged").
  - Ledger +16 rows (4602-4617, 2189.4756 core-h), `ffe2626`.
  - `src/dataset/label_map.py` + synthetic test, `b948bd9`. Maps at `b948bd9`:
    `runs/labels/umbrella-v1/label_map.tsv` (960 rows), `umbrella-v1b/label_map.tsv` (60).
    The 6 failed jobs give their converged frames: 4586 61-82, 4598 83-142, 4588 261-282,
    4599 361-422, 4592 661-680, 4594 861-922 (248 frames); their kept frames now also pass
    the per-frame checks (steps, positions, force elements).
  - Part B amended before any Part B job or result: 2.0 kcal/mol, E2 and E3 added, verdict
    per channel; ID-4 replaces ID-2 (withdrawn), `b59e736`.
  - δ(t) in `analysis/phase0/umbrella_check.py` + test, `46413b7`; run on the 51 windows at
    `46413b7` -> `runs/phase0/umbrella-check-2026-12-11/`. Checks: 51 complete, input ok,
    no missing steps; step 0 = COORD 51/51; δ step 0 = start_delta 19/19; chained COORD =
    neighbour's last frame 32/32; 51 δ files, steps 0-1500. Negative control: the test
    fails on the old code.
  - `analysis/phase0/partb_frames.py` + test, `ef3e7e8` (negative control: "first" instead
    of "last" frame fails 2 tests); run -> `runs/phase0/partB/frames/`: 27 of 27 frames,
    none missing; E3 +0.15 taken from w+0.20 (w+0.10 had none within 0.05 Å). Independent
    plain-Python δ from the written frames: within 5e-7 Å of the comment.
  - `analysis/phase0/partb_clusters.py` + test, `0c89866`; run -> `runs/phase0/partB/clusters/`:
    E1 36 atoms (Zn 457), E2 36 (Zn 445), E3 60 (Zn 457, and Zn 446 of the acceptor Cl 460
    with its shell); charge 0 in all three; largest interatomic distance 10.46, 12.49,
    15.71 Å. δ = -0.7 frames: 49 urea, 17 water, 16 Zn, 32 Cl in each.
  - `src/partb/make_cluster_job.py` + test, `9630ed8`; 14 levels, `a3bd051` (the T1 inputs
    are byte-identical with the new code; the 14 E3 inputs pass `cp2k.psmp --check`; every
    basis, AUX_FIT basis and potential name is in its module data file).
  - pB-T1 4621 submitted 05:59:10 on n12 from `runs/phase0/partB/tests/T1` at `9630ed8`
    (112 MPI x 2 OpenMP, --mem=0): E1 δ = -0.7 cluster, PBE-D3/DZVP 650/65 then HF + RI-MP2
    /ccGRB-T 800/60. 4621 COMPLETED 06:10:19, exit 0:0, 00:11:09; ledger +1 row
    (41.6267 core-h). PBE: exit 0, 259 s. MP2: exit 0, 409 s, but its energy is broken
    (Problems).
- Results:
  - Dataset labels complete: 1020 of 1020 frames (v1 840 train + 120 test, v1b 60 train);
    none dropped.
  - Not registered: label maps, δ run (with OVL later), Part B frames and clusters (inputs).
- Decisions (owner, 2026-12-11):
  - "ok, pode fazer o ledger e o commit"; "ok, pode fazer o mapa".
  - Order: "Vamos terminar de gerar todo o dataset, confirmar a precisao do metodo usado na
    rotulagem para depois fazer 2 e 3" (export and δ/OVL after Part B); 1 kcal/mol too strict.
  - "ok, 2 kcal/mol e estende para E2 e E3"; "ok, pode aplicar os diffs e commitar".
  - "ok, pode começar pelo passo 1" (δ), then steps 2, 3, 4; "ok, pode submeter o T1";
    "ok, pode aplicar, commitar e rodar o /end-session" (levels).
  - Agent choices in the approved diffs: ±0.15 from w±0.1 then w±0.2; E3 cluster with the
    acceptor's Zn and its shell; periodic layer E1 only; labels kept only if adequate in
    all three channels; one basis and pseudopotential (TZV2P-MOLOPT-PBE-GTH, GTH-PBE, UZH)
    for every non-label functional; D3 zero damping; ADMM2 with admm-tzp, PBEX or BECKE88X;
    RPA@PBE, minimax 12 points; MP2 with GTH-PBE (no GTH-HF for Cl or Zn in the module).
    Provisional for T1, to converge in T2: 6 Å vacuum, MP2 cutoff 800/60, RI_AUX LARGE.
- Problems:
  - `partb_clusters.py`: the first internal check (pairs closer than L/2 only) missed a
    broken unwrap (negative control: the E3 test still passed). Fixed before the commit:
    pairs within 4.0 Å in the periodic frame must keep their distance, and no pair may be
    closer in the cluster than its minimum image.
  - r2SCAN-D3: this CP2K build has no D3 parameters for r2SCAN; level not made.
  - D3 table names for PBE0, BLYP, B3LYP not confirmed in the binary (CP2K aborts if missing).
  - pB-T1 PBE: the first inner SCF loop from ATOMIC reached 100 steps; the outer loop
    converged (2 outer iterations, 116 steps).
  - pB-T1 MP2 (4621, `E1_d-0.70_mp2_ccgrb-t_c800.out`): HF converged (26 inner steps,
    outer loop in 2 iterations, 0 warnings), then "MP2 Exchange Energy =
    8273589247.22735595703125" and `****` (format overflow) for the MP2 Coulomb energy, the
    SO/SS components and the total energy. RI: 2968 auxiliary functions (auto RI_AUX
    LARGE), 792 basis functions, 61 occupied, 731 virtual; peak 1809 MiB per rank; MP2 part
    22.2 s. Root cause not established. Candidates to test: ERI_METHOD OS (agent's choice
    for non-periodic) against the default; virtual-orbital energies after an OT SCF.
  - Agent: a command with `rm -rf` was denied by the settings; redone without it.
- Next:
  - Find why the T1 MP2 energy is broken: propose a small diagnostic job (same input with
    ERI_METHOD default instead of OS; SCF by diagonalization instead of OT), owner's ok.
  - Then pB-T2: convergence of ΔE(δ -0.7 -> +0.7) in E1 for cutoff, vacuum, RI size, RPA
    quadrature; ccGRB-Q time; the D3 names of PBE0, BLYP, B3LYP.
  - r2SCAN-D3 decision; then Part B on the 27 frames; claim ID-4.

## 2026-12-10 — neumann — Batch checked; one-window label jobs submitted (4602-4617)
- Goal: check the ended label jobs and the E3 chain; see which nodes are free; label every
  missing frame (owner: "vamos analisar quais nós estão vazios, se tem ainda simulações
  rodando e por fim submeter todos os frames que precisam ser rotulados").
- Done:
  - At start: queue empty. E3 w+0.80 4585 COMPLETED 10:34:12 (`part1/` steps 0-678 from
    4573, window dir 679-1500); w+0.90 4574 COMPLETED 19:41:46 at step 1500. Part C: 51 of
    51 windows complete.
  - `check_labels.py` on the 8 ended batch jobs: PASS 4587 (161-260), 4595 (461-560),
    4600 (561-660), 4601 (761-860); FAIL on SCF 4598, 4588, 4599, 4594 (Problems).
  - Nodes at 20:05: n09-n12 idle; n01-n08 idle (no CP2K there); n03 down; 8 held jobs of
    another user; none of ours.
  - Ledger +10 rows (4574-4601, 4393.8578 core-h), `b872cd7`.
  - Doc (Batch): the five failures, the step-650 pattern, the one-window rule and plan,
    `87f9d8b`.
  - `runs/labels/umbrella-v1b/` at `87f9d8b` (`select_frames.py`, E3 w+0.70, +0.80, +0.90,
    test δ0 ±0.40): 60 frames, E3 train 60, none skipped. `frames.xyz`, `COORD.xyz` and
    `manifest.tsv` byte-equal to a dry run in scratch; frames 1, 22, 24, 25, 40, 41, 60
    identical to their source steps (w+0.80: step 600 from `part1/`, 700-1500 from the
    window dir).
  - 16 job dirs at `87f9d8b` (`make_label_jobs.py`). Checks: `COORD.xyz` = first frame of
    each (negative control: frame 144 differs from the COORD of 143-160); 5 input lines
    differ from the legacy input; job name, node and commit as planned; v1: 252 new frames,
    0 overlap with the 708 labelled, union = 1..960; v1b: 1..60.
  - Submitted 20:19 with `--dependency=singleton`: 4602-4604 `lab-n12a` (143-160, 301-320,
    681-700); 4605-4607 `lab-n12b` (283-300, 321-340, 701-720); 4608-4609 `lab-n12c`
    (341-360, 721-740); 4610-4611 `lab-n12d` (423-440, 741-760); 4612-4613 `lab-n09`
    (441-460, 923-940); 4614-4615 `lab-n10` (941-960, v1b 1-20); 4616-4617 `lab-n11`
    (v1b 21-40, 41-60). The first job of each chain started 20:19:13; `REFTRAJ.out`
    written, `.err` empty.
- Results:
  - v1: 708 of 960 frames labelled (the 4 passing jobs, T1-T3, and the frames before each
    failure). Missing before this submission: 143-160, 283-360, 423-460, 681-760, 923-960.
  - Time per frame, median of frames 2-N (`check_labels.py`): n12 4600 107.6 s, 4601
    119.1 s, 4588 113.3 s, 4599 118.1 s (four label jobs or three plus E3 on the node);
    n11 4595 168.3 s; n10 4594 173.7 s. Frame 1: 674.4-719.5 s on n12, 897.9 s n11,
    1131.7 s n10.
  - Step-650 pattern (not a result; doc, Batch): every window holds 20 frames from index
    1 mod 20 (48 of 48), so step 650 is a window's third frame. Step-650 frames with an
    earlier window in the same job: 5 of 27 failed; in a job started in their window: 0 of
    12. The input's SCF guess is ASPC extrapolation over previous frames (in each
    `REFTRAJ.out`). Hypothesis, not tested: at step 650 the guess still draws on the
    previous window.
  - Not registered (dataset generation, exempt from the reading rule).
- Decisions (owner, 2026-12-10):
  - "ok, pode fazer tudo e submeter os 16": ledger commit; reruns and new frames in one
    window per job, from SCF_GUESS ATOMIC, input unchanged (replaces "rerun to the end of
    the range"); `umbrella-v1b` for E3 w+0.70 to +0.90; 16 jobs, n12 four chains, n09-n11
    one each. This also settles the pending rerun of 681-760.
- Problems:
  - 4598 FAILED 08:50:48, exit 1: frame 143 (E1 δ0 +0.00, step 650) "SCF run NOT
    converged"; 83-142 kept.
  - 4588 FAILED 07:23:22: frame 283 (E1 +0.70, 650); 261-282 kept.
  - 4594 FAILED 09:43:41: frame 923 (E3 +0.50, 650); 861-922 kept.
  - 4599 FAILED 11:13:17: frame 423 (E2 -0.30, 650); 361-422 kept.
  - Root cause not established; see the step-650 pattern. With the old rule a rerun ran
    across windows again: 4598 converged 83 from ATOMIC, then failed at 143.
  - Cost of one window per job: a slow first frame per job (674-1132 s against 108-174 s).
  - Agent: the first dry run of `select_frames.py` failed on argument order
    (`--test-delta0` took the window dirs); the first check script read `COORD.xyz` as
    xyz (it has no header). Both fixed before any output was used.
- Next:
  - ~22:45-23:00 (estimate from today's medians): the 16 jobs end. `check_labels.py` on
    each; a failed frame is rerun to the end of its window (owner's ok); ledger.
  - Frame → job map (v1 reruns overlap; v1b) for the extxyz export.
  - δ(t) and OVL in `umbrella_check.py`; run on the 51 windows; register. Then Part D.
  - Part B (9 E1 frames): the E3 chain has ended; ask the owner when to start.

## 2026-12-10 — neumann — Power outage recovered; check_labels.py; label batch running
- Goal: recover the E3 chain after the NODE_FAIL of 4573; check T1-T3; plan and submit the
  label batch (owner's ok for each step).
- Done:
  - At start: 4572 (E3 w+0.70) COMPLETED at step 1500; 4573 (E3 w+0.80) NODE_FAIL at
    2026-12-09 18:07:22, step 678; 4574 PENDING, DependencyNeverSatisfied; T1-T3
    (4582-4584) COMPLETED, "frames labelled 20 of 20" each.
  - Cause of the NODE_FAIL: a power outage. The headnode booted 2026-12-09 18:04:10 with no
    shutdown record; n09, n05 and n12 booted 18:05:54-18:06:51. n01, n02, n04, n08, n10
    and n11 stayed down*: no ping on eth or ib0, no DHCP request.
  - Nodes (the owner ran xCAT `rpower`): `stat` gave "on" for the six (hung before PXE);
    `on` changed nothing; after `reset` (~05:56) DHCP 05:57:24-05:57:47, BootTime
    05:57:03-05:57:24, slurmd 05:59:35-06:00:11, all idle (ReturnToService = 2).
  - E3 w+0.80 resumed: 4585 (n12) at 05:06:01 from step 678 with its `submit_n12.sh`
    (outputs to `part1/`, STEPS 822, SCF_GUESS RESTART); step 679 at 05:07:12 (49.5 s);
    `scontrol update` set 4574 to afterok:4585. Repo clean at `eb5a1b5`. Step 1000 at 07:06.
  - Ledger: +5 rows (4572, 4573, 4582-4584; 1825.0889 core-h), `754ddac`; at session end
    +2 rows (4586, 4592; 99.9911 + 173.4044 core-h).
  - `src/dataset/check_labels.py` and 11 synthetic tests (`45e2f6f`); the 23 dataset tests
    pass on Python 3.6.8. Run on T1-T3 and T0: all PASS (Results).
  - Batch: 9 dirs of 100 frames (61-960) made at `45e2f6f`; checks: diff to the legacy
    input = the five lines, `COORD.xyz` = first frame of each range (negative control on
    frame 62 differs), `submit.sh` vs T1/T2, coverage 1..960. Submitted 4586-4594 at 05:23
    with `--dependency=singleton` (n12 `lab-n12`, n09 `lab-n09`). Plan in the doc (`87c68a8`).
  - 06:17, n10 and n11 back: 4594 (861-960) moved to n10 (`scontrol update`); 4589-4591
    cancelled before they ran; 361-460 and 461-560 remade for n11, 561-660 for n10 at
    `87c68a8` (4595-4597). The three unrun dirs were deleted first (`rm` is aliased to
    `rm -i`; `/bin/rm -f` on their four files).
  - 4586 failed on frame 83 (Problems); rerun of 83-160 as 4598 (n12) at `87c68a8`.
  - 06:23, n12 filled (owner): 4588 renamed `lab-n12b`, 4598 `lab-n12c`; 4593, 4596 and
    4597 cancelled before they ran; 361-460, 561-660 and 761-860 remade for n12 at
    `87c68a8` (4599-4601). n12 448/448 CPUs: E3 + three label jobs. n10 and n11 keep 4594
    and 4595.
  - Doc `docs/dataset-umbrella-labels.md`: tool line (`45e2f6f`), plan (`87c68a8`),
    redistribution and SCF rule (`902e33f`). Glossary: label chain.
- Results:
  - `check_labels.py` on T1-T3 and T0, all PASS: frames 20 of 20 (T0 5 of 5) in `.ener`,
    forces, positions and `.out`; positions max |dx| = 0; step labels 1..20, 21..40,
    41..60 (T0 1001..2009); 0 "SCF run NOT converged"; no stress tensor printed.
  - Time per frame, median of frames 2-20: n12 108.8 s (112 ranks, beside 4572), n10
    173.8 s (64), n11 176.5 s (48); frame 1: 627.5, 1125.8, 914.3 s. n09 (4592): frame 1
    1138.8 s, frames 2-4 153.5-159.6 s. n12 (4586): frames 2-6 96.3-107.2 s.
  - E3 step with one label job beside (4572 around T1): median 20.62 s before, 22.47 s
    during, 20.71 s after.
  - Legacy label runs: 0 "SCF run NOT converged" in the 10 `REFTRAJ.out` (934-980 frames
    each; none has "PROGRAM ENDED").
  - Not registered (dataset generation, exempt from the reading rule).
- Decisions (owner, 2026-12-10):
  - "ok, pode resubmeter o w+0.80 e ajustar o 4574"; "ok, pode commitar o ledger"; "ok,
    pode fazer o check_labels.py"; "ok, pode aplicar no doc e commitar".
  - Asked whether the label level was tested for proton transfer: no, that is Part B
    (claim ID-2, pending). Owner: "mantém o ADR-0102, pode gerar os 9 diretórios"; the
    batch runs now and Part B gives the error of PBE-D3 afterwards.
  - "ok, pode submeter os 9 e commitar o doc"; "ok, pode redistribuir o batch assim";
    "ok, enche o n12 e move os 3 jobs pra ele".
  - SCF rule (doc, Batch): "ok, aprova a regra e pode submeter o 83-160". A failed frame k
    is rerun as the first frame of a new job (SCF_GUESS ATOMIC); dropped and listed only if
    it fails again; no IGNORE_CONVERGENCE_FAILURE; the legacy input is unchanged.
  - Agent, small: 100-frame jobs (an n09 job below ~6 h at the T2/T3 times); one Slurm
    name per chain.
- Problems:
  - 4573 NODE_FAIL from the power outage; 4574 waited with DependencyNeverSatisfied until
    re-pointed. 4573 kept its restart, so 678 steps were not lost.
  - The six nodes were hung "on", not off. The agent first told the owner to use `rpower on`
    (wrong guess); `reset`, the owner's first plan, fixed it.
  - 4586 FAILED 06:17:12, exit 1: frame 83 (E1 δ0 -0.30, step 650) "SCF run NOT
    converged" (`qs_scf.F:605`). OT DIIS stuck at gradient ~9e-7, then OT SD to 100 inner
    steps; the outer criterion (1e-6) was met, the inner one (1e-7) not, so CP2K aborts.
    Frames 61-82 kept; rest in 4598.
  - 4592 FAILED 06:44:55, exit 1: frame 681 (E3 δ0 -0.70, step 550, the first frame after
    the E2 frames) not converged: gradient 1.4e-7 at inner step 100. Frames 661-680 kept.
    681-760 not yet rerun (owner's ok pending).
  - In both failed jobs the ABORT box sits at the top of `REFTRAJ.out` (header
    overwritten); `check_labels.py` fails such partial jobs by design.
  - The umbrella frames, 25 fs apart, converge slower than the legacy frames (1 fs apart,
    equilibrium AIMD); more SCF failures are expected, mostly near the barrier.
- Next:
  - Owner's ok: rerun 681-760 (n09 is free).
  - The full-n12 check (E3 step, label time per frame) was still running at session end.
  - ~10:00-11:30: 4598, 4587, 4588, 4594, 4595 and 4585 end; `check_labels.py`; reruns for
    SCF failures; ledger. ~13:30: 4599-4601 end; all v1 labels; partial jobs: which job
    holds each frame, for the extxyz export.
  - E3: 4574 after 4585 (~19:30-20:30); then the second selection (E3 w+0.70 to +0.90) and
    its labels; δ/OVL code.

## 2026-12-09 — neumann — T0 passed; test jobs T1-T3 submitted
- Goal: check T0 (4581) against the legacy labels; if it passes, make and submit T1-T3
  (owner's ok).
- Done:
  - At start T0 had ended: 4581 COMPLETED 07:32:03-07:46:31, exit 0; `commit_at_start.txt`
    "frames labelled 5 of 5". Its ledger row (27.0044 core-h) was already appended but not
    committed; committed at `76c2fe6`.
  - `check_t0.py` (`61f8add`) on `runs/labels/umbrella-v1/tests/T0` against
    `~/zinco-ml/reftraj/300/set-1`: PASS (Results).
  - Independent check of the zero ΔF (interactive, not kept):
    - the two force files differ (md5) and sit at different paths;
    - the first 5 legacy force blocks equal the T0 blocks row by row (491 rows each; forces
      are printed with 8 decimals);
    - the `.out` energies differ by up to ~4e-12 Ha: two separate calculations, not a copy.
  - T1-T3 made with `make_label_jobs.py` at `76c2fe6` (clean tree), in
    `runs/labels/umbrella-v1/jobs/`:
    - `f0001-0020`, T1-n12 (n12, 112 x 1): frames 1-20 = E1 δ0 -0.70, train;
    - `f0021-0040`, T2-n10 (n10 exclusive, 64 ranks): frames 21-40 = E1 δ0 -0.60, train;
    - `f0041-0060`, T3-n11 (n11 exclusive, 48 ranks): frames 41-60 = E1 δ0 -0.50, train.
    - checks: diff to the legacy input = the five lines only; `COORD.xyz` = frames 1, 21,
      41 (491 atoms); `submit.sh` loads `cp2k/2024.1-gcc-12.2.0-iy4ur5k`, commit `76c2fe6`.
  - Submitted at 08:03: 4582 (n12), 4583 (n10), 4584 (n11). `REFTRAJ.out`: 112, 64 and 48
    ranks, 1 thread, CP2K 2024.1; `slurm-*.err` empty. At 08:04, no frame done yet.
- Results:
  - T0 passes the rule (`docs/dataset-umbrella-labels.md`, Jobs), all 5 frames:
    - |ΔE| = 0 in `.ener` (9 decimals), at most 4.093e-12 Ha in `.out`;
    - max |ΔF| = 0 (vector norm and component);
    - positions written by CP2K: max |dx| = 0, elements equal;
    - 0 "SCF run NOT converged"; no stress tensor printed.
  - T0 time (`.ener` UsedTime; n12 shared with 4572): frame 1 633.66 s, frames 2-5
    50.02-65.36 s. These legacy frames are 2 fs apart; the new frames are 25 fs apart, so
    the cost per frame comes from T1-T3.
  - Not registered (dataset test, exempt from the reading rule).
- Decisions (owner, 2026-12-09):
  - "ok, pode rodar o check_t0"; "ok, pode fazer 1 e 2" (commit the ledger row; make the
    T1-T3 dirs); "ok, pode submeter os três".
  - Agent, small: T1-T3 dirs named `fNNNN-NNNN` under `jobs/` (production labels, kept);
    Slurm names T1-n12, T2-n10, T3-n11.
- Problems:
  - The 4581 ledger row was appended at 07:47:47 (its timestamp), after the end-of-session
    commit (07:40:50), and left uncommitted. Fixed by `76c2fe6`.
  - Open: no tool yet for the checks on every label job (doc, Jobs); `check_t0.py` only
    compares with the legacy labels.
  - Open (2026-12-09): wavefunction extrapolation over 25 fs; T1-T3 measure its cost.
- Next:
  - Proposed, no owner answer yet: `src/dataset/check_labels.py` (frames, positions, SCF,
    stress; synthetic test first).
  - When 4582-4584 end: per-job checks; time per frame on n12, n10 and n11; ledger.
  - Then size the batch (jobs for n09-n11 below ~6 h) and ask for each job.
  - E3 chain: 4572 running (n12), 4573-4574 pending; after 4574 the second selection;
    δ/OVL code.

## 2026-12-09 — neumann — Frame selection umbrella-v1 run; test job T0 submitted
- Goal: run the frame selection and the test job T0 (owner's ok).
- Done:
  - Selection: `select_frames.py` at `7943f3c` (clean tree), on the 51 window dirs with
    `--skip-incomplete`, into `runs/labels/umbrella-v1/` (17 s):
    - 960 frames, 491 atoms, 48 windows;
    - E1 train 300 / test 40; E2 300 / 40; E3 240 / 40;
    - skipped: E3 w+0.70 (last step 407), w+0.80 and w+0.90 (not started).
  - Independent check of the selection (scratch script, not kept):
    - sha256 of the three files = `selection.json`; comment lines 1..960;
    - 20 steps (550..1500) per window; test windows exactly δ0 = ±0.40 in each channel;
    - 24 sampled frames (4 test) equal to the last copy of their source step (max |dx|
      0.0 Å), with the manifest's source file and comment;
    - `COORD.xyz` = frame 1, headerless (`@INCLUDE` in &COORD, as the legacy one); element
      order = legacy set-1 `COORD.xyz`; Zn16 Cl32 C49 N98 O66 H230.
  - T0 made with `make_label_jobs.py` (`7943f3c`) in `runs/labels/umbrella-v1/tests/T0`:
    - legacy set-1 `PRODUCTION-pos-1.xyz`, positions 1001-1009, stride 2 (5 frames), n12
      112 x 1;
    - diff to the legacy input: STEPS 5, TRAJ_FILE_NAME (absolute path), LAST_SNAPSHOT
      1009; FIRST_SNAPSHOT and STRIDE equal the legacy ones;
    - `COORD.xyz` = position 1001 = first frame of the legacy `REFTRAJ-pos-1.xyz`.
  - T0 submitted: job 4581 (n12), started 07:32:03. At 07:38 frame 1 was still in its
    SCF: 37 OT DIIS iterations, 3.3-3.4 s each.
  - `src/dataset/check_t0.py` (commit before this log). It applies the T0 rule; |ΔF| is
    the per-atom vector norm, fixed in the doc before T0 ended. Self-test: the legacy dir
    against itself gives ΔE = ΔF = Δx = 0 (fails only on the frame count, 978 of 5).
  - Read-only facts of the legacy labels (set-1):
    - layout: 224 ranks x 2 threads on n12 (`script-epyc`; its echo "MPI ranks: 56" is
      hard-coded text);
    - frame 1: 1155 s, 116 OT DIIS iterations; frames 2-39: 15.47-20.21 s (median 15.55),
      13-18 iterations;
    - the legacy input has `FFTW_PLAN_TYPE EXHAUSTIVE`; the window inputs do not;
    - REFTRAJ counts FIRST_SNAPSHOT by position in the file (position 1 = i 1001). Row 1 of
      `.ener` is labelled 1001, later rows take the "i =" of the source comment (2003,
      2005, ...);
    - `REFTRAJ.out` prints no stress tensor: the legacy labels carry no virial.
  - Doc `docs/dataset-umbrella-labels.md`: status, T0 norm and check tool, stress note.
    Glossary: T0-T3.
- Results: none registered (dataset generation; T0 still running).
- Decisions (owner, 2026-12-09):
  - Selection run: "ok, pode rodar a seleção". T0 submission: "ok, pode submeter o T0".
  - Agent, small: T0 under `umbrella-v1/tests/`, apart from `jobs/`, so that its labels
    never mix with production. The selection ran on all 51 dirs with `--skip-incomplete`,
    so the output lists the open windows.
- Problems:
  - The first run of the selection check failed on `COORD.xyz`: the checker assumed an
    xyz header. The file is the headerless &COORD include, like the legacy one. The checker
    was fixed, not the data.
  - Open: the new frames are 25 fs apart (legacy 1 fs), so the default wavefunction
    extrapolation may help little. SCF cost per frame unknown until T1. Changing the guess
    would change the legacy input beyond the five lines: owner's decision, and T0 again.
- Next:
  - When 4581 ends: `python3 -I src/dataset/check_t0.py runs/labels/umbrella-v1/tests/T0
    ~/zinco-ml/reftraj/300/set-1`; pass or fail by the rule; ledger.
  - If T0 passes: owner's ok for T1 (n12), T2 (n10), T3 (n11); then the batch.
  - E3 chain (4572 running; 4573-4574); after 4574 the second selection; δ/OVL code.

## 2026-12-09 — neumann — Dataset plan (ADR-0102); frame selection and label tools
- Goal: check the chains; plan the new dataset after Part C; prepare the frame selection
  and the labelling.
- Done:
  - Queue: the 9 project jobs ended since 2026-12-07 are COMPLETED 0:0, each window at step
    1500 with "PROGRAM ENDED" (E2 4557-4559; E3 4566-4571). Windows complete: E1 17/17, E2
    17/17, E3 14/17. At session end 4572 (E3 w+0.70, n12) runs (step 257 at 06:31);
    4573-4574 pending. 21.11-22.12 s per step (E3 w+0.40 to +0.70, steps 2 on); estimated
    end of 4574: 2026-12-10 about 07:30-08:40.
  - Ledger: +9 rows (since 2026-12-07), 9320.3289 core-hours; 6 jobs outside the project
    skipped (4543-4545 hidrotopia, 4578-4580 c6-c16).
  - `src/dataset/select_frames.py`, `src/dataset/make_label_jobs.py`, 12 tests in
    `src/dataset/tests/` (Python 3.6) (`15cc326`). Dry run of the selection on the 48
    complete windows (scratch, not kept):
    - 960 frames, 491 atoms, the same atom order in E1, E2 and E3;
    - 10 sampled frames identical to their sources.
  - Read-only checks of the legacy data:
    - The ten `REFTRAJ.inp` are identical.
    - The legacy labels and the windows ran the same CP2K build (2024.1, compiled
      2024-02-19).
    - The local `BASIS_MOLOPT` equals the module's.
    - Pools `~/zinco-ml/reftraj/data/`: treino_val 3901/1937/934 and teste 974/960/942
      frames (300/400/500 K). Test runs (matched by frame energies): set-5, set-8, set-10.
  - Force autocorrelation of E3 w+0.00, to choose the stride (interactive, not
    registered): table in `docs/dataset-umbrella-labels.md`.
  - ADR-0102; `docs/dataset-umbrella-labels.md`; `CLAUDE.md` Project narrowed to 1:3:1
    (`15cc326`). Glossary: label level, leakage, REFTRAJ.
  - Paper question (owner: does this justify a new article?). Agent's answer in chat: yes,
    with conditions.
    - Core analyses:
      - AIMD reference (ID-1, Part D) and the label-level error (Part B);
      - reactive validation of the new model;
      - MLMD event statistics at scale;
      - MLMD umbrella over many pairs, giving an internal constant and speciation;
      - dependence on T (300-400 K);
      - back-check of the published structure and diffusion.
    - Weak points:
      - PBE-D3 error on proton transfer (fix: free-energy perturbation to a hybrid);
      - one composition;
      - nuclear quantum effects;
      - long range (test: box size);
      - the published model's own events;
      - no experimental anchor.
- Results: none registered (no experiment ended).
- Decisions (owner, 2026-12-09; ADR-0102):
  - No active learning ("força bruta"). Dropped: (b) AIMD from post-transfer frames and
    (c) neutral defect cells.
  - Labels at the legacy level, with the legacy input. Part B now measures the error of
    PBE-D3; its rule is unchanged.
  - Composition 1:3:1 only; project question rewritten ("pode reescrever a pergunta").
  - Frames every 25 fs after 250 fs, 20 per window (agent recommended it from the
    autocorrelation; 12.5 fs was offered). Test split: windows δ0 = ±0.40 ("25 fs, split
    ok").
  - Training files merged on SDumont after the labelling.
  - Labels on every free node, n09-n11 included. Each job still needs the owner's ok
    first.
  - δ/OVL code may be written before the chains end, tested on synthetic data ("ok"). Not
    done this session.
- Problems:
  - Not decided: DFT check on MLMD frames as validation of the trained model (proposed
    2026-12-09; ADR-0102 TODO).
  - The MACE training files are not in `~/zinco-ml` (on SDumont, owner); the legacy pools
    hold more frames than the SI's training and test counts (owner: SI counts rounded).
  - The published article (`acs.jpcb.6c04316.pdf`) is not yet on neumann; the paper answer
    rests on the SI text in `docs/legacy-dataset.md`.
- Next:
  - Owner's ok, then run the selection into `runs/labels/umbrella-v1/` and submit the test
    jobs T0-T3 (n12, n12, n10, n11).
  - Then the label batch.
  - After 4574: second selection (E3 w+0.70 to +0.90), δ/OVL, Part D, Part B.

## 2026-12-07 — neumann — Part C quality checks; gap in window overlap defined
- Goal: check the jobs and the complete Part C windows; use of the idle n09-n11.
- Done:
  - Queue: the 28 project jobs ended since 2026-12-04 are all COMPLETED 0:0 (E1 4519-4526,
    4548, 4549, 4576, 4577; E2 4546, 4550-4556; E3 4547, 4560-4565, 4575). Windows complete
    at 2026-12-07 06:07: E1 17/17, E2 14/17, E3 8/17. Running at session end: 4557 (E2
    w+0.70), 4566 (E3 w+0.10), both n12; pending 4558-4559, 4567-4574.
  - `analysis/phase0/umbrella_check.py` (`4a2f680`): per complete window, inputs (restraint
    atoms, target, K, STEPS, TIMESTEP, TEMPERATURE), steps missing or repeated over the
    parts, continuity at part boundaries, T, conserved-quantity drift, start geometry
    (step 0 = COORD.xyz; chained: COORD.xyz = neighbour's last frame). No δ, no overlap.
    Run on all window dirs into `runs/umbrella/check/2026-12-07/` (before the commit, same
    file: its JSON says commit `7e2225f`, dirty tree). Not registered.
  - Ledger: +28 rows (since 2026-12-04), 31943.5734 core-hours; 2 jobs outside the project
    skipped.
  - Gap amendment (below) applied to `docs/phase0-event-audit.md` Parts C and D and to
    `docs/claims.md` ID-3; glossary: gap, OVL.
- Results (QC of the 39 complete windows, `runs/umbrella/check/2026-12-07/`):
  - Inputs as designed in all 39. Steps 0-1500, none missing. Repeated steps only in E2
    w-0.10 (26, steps 801-826): copies differ by at most 4.47e-06 Ha and 4.42e-06 Å.
  - Part boundaries (20 windows): largest per-step atomic displacement 0.0262-0.0358 Å vs
    0.0369-0.0474 Å inside the parts; conserved-quantity step change 0.0012-0.0215 vs
    0.0158-0.034 meV/atom. No jump.
  - Start: step 0 = COORD.xyz in all 39; every chained window starts from its
    neighbour's last frame.
  - T after 250 fs: mean 295.5-303.2 K, std 7.6-11.8 K. First 250 fs: E1 325.4-343.6 K
    (starts from 400 K frames), E2 302.1-307.7 K, E3 300.1-309.2 K.
  - Conserved-quantity drift, whole window: E1 -0.162 to -0.116, E2 -0.094 to -0.068, E3
    -0.097 to -0.073 meV/atom/ps; t > 250 fs: E1 -0.105 to -0.066, E2 -0.112 to -0.033,
    E3 -0.102 to -0.039 (E1's excess is the hot start).
  - n12 window wall time since 2026-12-05: 8:54:43-9:21:06 (4552-4556, 4562-4565).
    Estimated end: E2 2026-12-08 about 08-09 h, E3 2026-12-10 about 06-10 h.
- Decisions (owner, 2026-12-07):
  - Gap in window overlap (undefined in the Part D rule since 2026-12-01): agent proposed
    OVL < 0.03; owner asked 0.005 (agent advised against: about 5 shared frames of 1000,
    at the resolution floor; block-bootstrap resamples could lose the overlap), then
    "e 0.02? Poderia ser?" and "ok" to the diff: OVL < 0.02 of neighbouring δ histograms
    (t > 250 fs, 0.01 Å bins). Fixed before any δ was computed.
  - "vamos fazer tudo quando todos os jobs acabarem": δ and overlap, Part B and Part D wait
    for the end of the chains. The 2026-12-06 proposals (Part B now on n09-n11; fork the
    E3 chain, 2 windows per round from the same frame) are therefore not taken.
- Problems:
  - The Part D rule said "a gap in window overlap" without a definition; found and fixed
    before δ was computed.
  - The chains are geometric (each window starts from its neighbour's last frame), so
    the idle n09-n11 cannot take E2/E3 windows under the current protocol.
- Next: watch the chains; after the last E3 window, add δ(t) and OVL to
  `umbrella_check.py` (with a test), run it on the 51 windows with a clean tree and
  register; then Part D and Part B.

## 2026-12-04 — neumann — Windows stopped by a NODE_FAIL moved to n12
- Goal: check the Part C windows; move the stopped ones to the idle n12 (owner's request).
- Done:
  - Part C status: E1 5/17 complete (w-0.50 to w-0.10, 4514-4518), E2 7/17 (w-0.70 to
    w-0.20; 4450-4453 ran on n12, so the Later "E2 down-chain to AMD" is void), E3 0/17.
    Every complete window has steps 0-1500, no gap, no duplicate.
  - First real restart of the AMD windows: 4514-4518 each ran in 2 parts, steps continuous
    (4514: part 1 stopped at step 1171 after 10 h).
  - `src/umbrella/to_n12.py` (`48635f6`): `submit_n12.sh` = n12 layout (112 MPI) + v3
    parts loop, restart step from STEP_START_VAL. Checked with a fake CP2K on copies of the
    real windows (resume, WALLTIME stops, chain, rerun of a finished window, no progress,
    outputs without restart) and `cp2k.psmp --check` of the E2 part input.
  - `submit_n12.sh` in 32 windows; cancelled 4440-4449 and 4496-4511 (afterok on failed
    jobs) and 4527, 4528 (moved); submitted 4546-4577 on n12
    (`runs/umbrella/submit_n12_2026-12-04.sh`). Running at session end: 4546-4549 n12,
    4519 n10, 4520 n11, 4521 n09.
  - Ledger: +15 ended jobs and the 26 never-started cancelled chain jobs (cost 0, added
    with `--jobs`): 14412.1378 core-hours over 13 jobs, 2304.6355 of them in the 4
    NODE_FAIL jobs.
- Results:
  - Median s/step (steps > 2, complete windows): n11 48 ranks 33.25 s (4517); n09/n10 64
    ranks 31.61-31.93 s (4514, 4515, 4516, 4518). n11 is not much slower: E3 not kept off.
  - Mean T after 250 fs of the 12 complete windows: 296.8-303.2 K. δ(t) not computed yet.
  - Resume on n12: 4546-4549 continue from steps 800, 537, 526, 492; E2 w-0.10 steps
    801-803 repeat the old Epot within 2e-7 Ha; about 24 s/step with 4 windows on n12.
- Decisions (owner, 2026-12-04): "Redistribua os calculos parados na n12"; the plan (commit
  `to_n12.py`, 32 scripts, cancel 28, submit 32, the E2 chain replaced too, E1 4527-4528
  moved) "ok pra tudo". Recorded in `docs/phase0-event-audit.md`, Part C.
- Problems:
  - NODE_FAIL of n09-n12 at 2026-12-02 12:03:36 (the owner's m333 jobs 4425-4427 too):
    4439, 4495, 4512, 4513 stopped and the afterok chains of E2 and E3 became
    DependencyNeverSatisfied. Root cause not checked; n12 BootTime 2026-12-02T12:02:37.
  - v3 scripts cannot run on n12 (AMD pinning check, --exclusive) and v2 scripts have no
    restart logic: hence `to_n12.py`.
  - `cost_ledger.py add` (sacct -S) misses jobs that never became eligible (held by a
    dependency); added with `--jobs`.
  - Fake-CP2K test: Lmod's `module` is an exported shell function, so a PATH stub needs
    `env -i`; `module load` inside a pipe is lost (subshell); `rm -rf` is denied by the
    project settings.
- Next: Part C checks (δ(t), T, overlap) on the 12 complete windows; watch the n12 chains
  (a failed window stalls its chain: resume it with `submit_n12.sh`); Part B once E1 ends.

## 2026-12-02 — neumann — E1 and E3 windows moved to n09-n11 (CP2K in 10 h parts)
- Goal: use the idle AMD nodes for the Part C umbrella windows, E1 first (Part B needs it).
- Done:
  - Part C checks on E2 w-0.30 (4437) and w-0.20 (4438), both COMPLETED 0:0 (Results).
  - `make_windows.py --host amd`: n09-n11, one rank per physical core, CP2K in parts of
    at most 10 h restarted with EXT_RESTART; commit recorded at generation, which ends the
    "commit unknown" of the job scripts (`51d4041`; fixes `f336d99`, `56c7554`,
    `bda531f`, `3326578`; n11 joins `1b443f5`).
  - Restart tests on n09 (40 steps, WALLTIME 600): 4491 FAILED, 4493 overshoot, 4494
    COMPLETED with steps 0-40 in 3 parts, no gap, no duplicate (Problems).
  - Cancelled the unstarted v2 jobs E3 4454-4470 and E1 4471-4487.
  - v3 generated at `bda531f`: inputs = v2 + WALLTIME 36000 + restart dump every MD step
    (diff), `cp2k.psmp --check` 34/34. Submitted (`runs/umbrella/v3/submitted.log`): E3
    4495-4511 (afterok chain, first), E1 4512-4528. Pending jobs then set to NumTasks =
    NumCPUs = 96 (`scontrol update`; 4495 and 4512 were running with 128). Running at
    session end: 4495 n09, 4512 n10, 4513 n11 (48 ranks), E2 4439 n12.
  - Registered `results/umbrella-timing/` (jobs 4436, 4489). Ledger: +24 ended jobs and
    the 16 never-started cancelled E3 v2 jobs (cost 0).
- Results:
  - Time per step, steps 2-20 (`results/umbrella-timing/`): n12 112 ranks 24.0 s; n10
    64 ranks 30.1 s; two windows of 32 ranks at once on n10 54.3 and 54.7 s.
  - Restart fidelity (4494 vs 4489 A-64, same input, seed and layout): steps 0-12
    identical; steps 13-20 |ΔEpot| ≤ 3.5e-6 Ha. Same input on n09 and n10 gave identical
    energies (4491 vs A-64, steps 0-12).
  - Part C checks after 250 fs: E2 w-0.30 δ -0.336 ± 0.078 Å, T 299.0 K; w-0.20 δ -0.260
    ± 0.051 Å, T 298.9 K; their δ ranges overlap.
- Decisions (owner's ok, 2026-12-02): AMD layout one window per node, one rank per
  physical core, 10 h parts ("sim"); n11 in the pool and E3 moved to the AMD nodes,
  submitted before E1 for FIFO priority ("ok"); each fix and test job ("ok", "ok pra
  tudo"); wait for the test before submitting ("espera o resultado"). Recorded in
  `docs/phase0-event-audit.md`, Part C.
- Problems:
  - 4491: CP2K writes no restart file at a WALLTIME stop (dump every 100 steps), so the
    script restarted from step 0 and overwrote part 1; the no-progress guard stopped it.
    Fixed: restart dump every step on amd; never restart from step 0 over outputs.
  - 4493: after EXT_RESTART, CP2K counts STEPS from the restart step (ran to 46 with
    STEPS 40). Fixed: each part asks for the remaining steps.
  - `--exclude=n[01-08]` names n07, which does not exist ("Invalid node name specified").
  - `--ntasks=128` kept the jobs off n11 (96 CPUs); `scontrol update` needed NumTasks and
    NumCPUs both.
  - `rm` is interactive on neumann (a background command hung): use `/bin/rm`.
- Next: Part C checks per window as they end; first real restart of the AMD windows
  (part 1 ends about 10 h after 07:20); n11 s/step from 4513; E2 down-chain (4450-4453)
  to the AMD nodes once E1 is done (proposal).

## 2026-12-01 — neumann — Phase 0 redefined; Q0a final; umbrella windows submitted
- Goal: fix the phase-0 reading rules, run Q0a, start the umbrella seeds (Part C). The
  morning part closed without /end-session; this entry covers the whole day.
- Done:
  - Second reading of the background PDFs; FAPESP proposal summary (`7bf0885`).
  - Phase 0 redefined; Q0a rule fixed; audit script with tests (`4075efc`, fix `7bd22f0`).
  - Q0a run interactively at `7bd22f0` -> `runs/phase0/q0a/2026-12-01/`; registered as
    `results/phase0-q0a-audit/` (17 files, check OK); claim ID-1 final (`9882821`).
  - Exploratory proton-excursion analysis, no claim (`6a1e8f4`).
  - Parts B and D rules fixed, claims ID-2 and ID-3 pending; window generator
    `src/umbrella/make_windows.py` (`ea96941`); 1500 steps per window, Part D discards
    250 fs (`92a4e92`).
  - Test job 4436 (E1 w+0.00, 20 steps, n12): COMPLETED 0:0.
  - 51 windows (v2) submitted from `92a4e92` (`runs/umbrella/v2/submitted.log`): E2
    4437-4453 and E3 4454-4470 in afterok chains, E1 4471-4487. 4437 running.
  - Benchmark job 4489 on n10 (AMD EPYC 7501), `src/umbrella/bench_amd.sh` (`01d5590`),
    submitted from `01d5590`: one window at 64 ranks, then two at 32 ranks; running.
  - Ledger started: 4436, 21.1556 core-hours. Pushed `92a4e92`..`01d5590`.
- Results: ID-1 final (`docs/claims.md`): in 25 ps of legacy PBE-D3 AIMD, one E1 transfer
  and its reversal (set-7, 400 K), no other type, no health flag. Test 4436: 24.0 s/step
  at 112 MPI on n12 (steps 2-20).
- Decisions (owner's ok, 2026-12-01): phase 0 redefined; rules of Parts A, B, D; Part C
  umbrella for E1, E2, E3; CUTOFF 400 Ry; 1500 steps; Part D discards 250 fs (all in
  `docs/phase0-event-audit.md`). Later: ID-1 diff -> final, n10 benchmark to move the E1
  windows to n09/n10 ("ok pra tudo"); push ("pode ir").
- Problems:
  - E1 windows queue behind E2/E3: the owner's 3 m333 jobs (outside the project) hold 3 of
    the 4 n12 slots, and `scontrol top` is denied to users (priority/basic,
    SchedulerParameters empty: "Access/permission denied").
  - `commit_at_start.txt` of jobs 4436 and 4437 says "commit unknown": `git rev-parse`
    fails on n12 (root cause not checked); the commit is in `submitted.log`.
  - afterok chains: a failed window leaves the rest of its chain pending forever.
- Next: read 4489 (mean s/step, steps 2-20, per layout, vs 24.0 on n12); if worth it, E1
  v3 windows in 10 h parts (diff of `make_windows.py` first), cancel 4471-4487 and
  resubmit on n09/n10 (ask); Part C checks on 4437 when it ends.

## 2026-11-30 — neumann — Project start
- Goal: start zn-proton from lab-template (`docs/new-project.md`).
- Done:
  - GitHub repo `fileti-fileti/zn-proton` (owner) with a deploy key; alias
    `github-zn-proton` checked (`ssh -T`).
  - Clone of lab-template `24e4016` at `~/zn-proton`: `template` and `origin` remotes,
    hook, `data`/`runs`/`logs` symlinks to `~/zn-proton-store`; 52 tests pass; detect
    prints neumann.
  - Project section and status block in `CLAUDE.md`; ADR-0101; `docs/legacy-dataset.md`;
    `docs/background/` (scout and Q&A summaries with the reference corrections);
    glossary. All in this commit.
- Results: none.
- Decisions (interview, owner's answers 2026-11-30):
  - Question and phase-0 gate as in the Project section ("Sim, com fase 0").
  - Legacy dirs `~/zinco-dados-brutos`, `~/zinco-ml` read-only in place; model and MLMD
    paths TODO (ADR-0101).
  - neumann for CP2K, SDumont for training and MLMD.
  - Private repo; PDFs in the store only; docs in English, chat in Portuguese.
  - Project ADRs numbered from 0101 (template rule).
- Problems: none.
- Next: phase-0 reading rule (draft, owner's ok, pending claim ID-1); owner gives the
  model and MLMD paths and copies the PDFs to `data/background/`.

## 2026-11-18 — neumann — ADR-0017 carried over from hidrotopia-co2
- Goal: drop the teach-back in the template before the aimd-xgnt project starts from it.
- Done: ADR-0017 (lighter decision process) added with the number it has in
  hidrotopia-co2; ADR-0001 accepted; CLAUDE.md hard rules and task loop, experiment
  template, glossary, ADR index and the new-project ADR numbering updated (this commit).
- Results: none.
- Decisions: ADR-0017 (owner's ok, 2026-11-18); project ADRs numbered from 0101 (owner's
  ok, 2026-11-18).
- Problems: none.
- Next: `git pull template main` in aimd-xgnt before its first push.
