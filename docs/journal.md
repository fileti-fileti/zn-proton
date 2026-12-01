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
