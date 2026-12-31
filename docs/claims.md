# Claims

A number that is not here is not stated. Status: final, provisional or pending; add
"negative" when the result went against the hypothesis. The rule is fixed before the
result and never changed afterwards; a changed rule makes a new claim.

```
### ID-1. <the claim, as a question or a statement> (status)
- Rule, fixed before the result: ...
- Numbers: copied from the registered files or from a report script run on them, never from memory
- Reading: what the rule says the numbers mean
- Limits: seeds, sizes, what was not tested
- Evidence: results/<name>/ and the command that prints the table
- Method: link to the doc section. Jobs: IDs. Cost: from the ledger
```

### ID-1. How many proton transfers do the legacy PBE-D3 AIMD runs hold? (final)
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part A (fixed 2026-12-01,
  owner's ok). Descriptive: counts per temperature and type; no verdict, no rate.
- Numbers (events at τ_min 50/100/200 fs; per-run rows in `q0a_summary.tsv`, summed here
  per temperature):

  | T (K) | runs | ps scanned | events | frames with a moved H | labelled (unique) | labelled with a moved H | health flags |
  |---|---|---|---|---|---|---|---|
  | 300 | 5 | 12.5 | 0/0/0 | 37 | 4797 | 9 | 0 |
  | 400 | 3 | 7.5 | 2/2/0 | 781 | 2897 | 111 | 0 |
  | 500 | 2 | 5.0 | 0/0/0 | 259 | 1876 | 78 | 0 |

  The 2 events: set-7, H 394, O_wZn 392 -> O_u 25 at t0 = 2079.0 fs, back at 2278.5 fs
  (Zn-OH survival 199.5 fs, hence 0 at 200 fs).
- Reading: in 25 ps, one E1 transfer (Zn-OH2 -> free urea O) and its reversal, at 400 K;
  no other donor -> acceptor type; no health flag. "None" = none in the time scanned.
- Limits: 10 runs of a few ps at 300/400/500 K, one composition (16:49:17); PBE-D3 only.
- Evidence: `results/phase0-q0a-audit/` (commit 7bd22f0).
- Method: `docs/phase0-event-audit.md`, Part A. Jobs: none. Cost: none.

### ID-2. Which CP2K level reproduces the RI-MP2 energy profile of E1 within 1 kcal/mol? (withdrawn)
- Withdrawn 2026-12-11 (owner), before any Part B job or result: tolerance 2.0 kcal/mol and
  E2, E3 added. Replaced by ID-4.
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part B (fixed 2026-12-01,
  owner's ok).
- Numbers: none yet.
- Reading: none yet.
- Limits: one pair and motif, 9 frames from PBE-D3 umbrella windows, cluster model; MP2
  reference (no CCSD(T) in CP2K).
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part B. Jobs: none. Cost: none.

### ID-3. Are E2 and E3 minor relative to E1 at PBE-D3 in the 16:49:17 cell? (pending)
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part D (fixed 2026-12-01,
  owner's ok; gap in window overlap defined 2026-12-07, before any δ was computed).
  Outcomes per channel: minor / not minor / inconclusive.
- Numbers: none yet.
- Reading: none yet.
- Limits: one pair per channel, 0.5 ps umbrella windows, PBE-D3, one water-poor
  composition.
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part D. Jobs: none. Cost: none.

### ID-4. Which CP2K levels match the RI-MP2 profiles of E1, E2, E3 within 2 kcal/mol? (withdrawn)
- Withdrawn 2026-12-14 (owner), before any Part B production job: r2SCAN-D3 dropped, RPA
  cross-check at ccGRB-T, numerical settings fixed from pB-T2 and pB-T2b. Replaced by ID-5.
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part B (fixed 2026-12-01;
  amended 2026-12-11 before any Part B job, owner's ok: 2.0 kcal/mol, E2 and E3 added).
  Verdict per level and channel: adequate / not adequate / inconclusive; the label level
  (PBE-D3, DZVP-MOLOPT-SR-GTH) is one of the levels.
- Numbers: none yet.
- Reading: none yet.
- Limits: one pair and Zn motif per channel, 9 frames per channel from PBE-D3 umbrella
  windows, cluster model; MP2 reference (no CCSD(T) in CP2K).
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part B. Jobs: none. Cost: none.

### ID-5. Which CP2K levels match the RI-MP2 profiles of E1, E2, E3 within 2 kcal/mol? (withdrawn)
- Withdrawn 2026-12-29 (owner), before any Part B production RI-MP2 or RPA energy was read:
  reference RI-MP2 at ccGRB-T alone (ccGRB-Q does not run in this CP2K build, 4698).
  Replaced by ID-6.
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part B (fixed 2026-12-01;
  amended 2026-12-11 and 2026-12-14, owner's ok). Verdict per level and channel: adequate /
  not adequate / inconclusive; 10 DFT levels, the label level (PBE-D3, DZVP-MOLOPT-SR-GTH)
  among them. Seen before the 2026-12-14 amendment: the pB-T2 benchmark energies of the E1
  δ = ±0.7 frames.
- Numbers: none yet.
- Reading: none yet.
- Limits: one pair and Zn motif per channel, 9 frames per channel from PBE-D3 umbrella
  windows, cluster model; MP2 reference (no CCSD(T) in CP2K); numerical settings checked on
  E1 only.
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part B. Jobs: none. Cost: none.

### ID-6. Which CP2K levels match the RI-MP2/ccGRB-T profiles of E1, E2, E3 within 2 kcal/mol? (pending)
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part B (fixed 2026-12-01;
  amended 2026-12-11, 2026-12-14 and 2026-12-29, owner's ok). Verdict per level and channel:
  adequate / not adequate / inconclusive; 10 DFT levels, the label level (PBE-D3,
  DZVP-MOLOPT-SR-GTH) among them; reference RI-MP2/ccGRB-T, cross-check RPA@PBE/ccGRB-T.
  Seen before the 2026-12-29 amendment: the pB-T2 energies of the E1 δ = ±0.7 frames; the
  pB-T4, T5 and T6 total energies of single frames; the HF SCF iteration lines of the 3 RPA
  inputs that aborted in 4697 (doc, Part B).
- Numbers: none yet.
- Reading: none yet.
- Limits: one pair and Zn motif per channel, 9 frames per channel from PBE-D3 umbrella
  windows, cluster model; MP2 reference at ccGRB-T with no basis-set extrapolation and no
  CCSD(T) in CP2K; numerical settings checked on E1 only.
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part B. Jobs: listed here when read (from
  `runs/phase0/partB/prod/submitted.log`). Cost: from the ledger, when read.

### ID-7. Does the MACE model trained on dataset v2 reproduce PBE-D3 forces on held-out AIMD runs and umbrella windows well enough for MLMD? (pending)
- Rule, fixed before the result: `docs/training-protocol.md`, Reading rule (fixed 2026-12-31,
  owner's ok). Verdict on seed 1: adequate / not adequate / inconclusive.
- Numbers: none yet.
- Reading: none yet.
- Limits: errors against the PBE-D3 labels, not against experiment or a higher level (Part B,
  ADR-0103); one pair per channel; the δ-force bias uses DFT-sampled geometries, so it is not the
  free-energy error; one composition (16:49:17); stability in long MLMD is not tested.
- Evidence: none yet.
- Method: `docs/training-protocol.md`. Jobs: none. Cost: none.
