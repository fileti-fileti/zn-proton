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
