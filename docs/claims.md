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

### ID-1. How many proton transfers do the legacy PBE-D3 AIMD runs hold? (pending)
- Rule, fixed before the result: `docs/phase0-event-audit.md`, Part A (fixed 2026-12-01,
  owner's ok). Descriptive: counts per temperature and type; no verdict, no rate.
- Numbers: none yet.
- Reading: none yet.
- Limits: 10 runs of a few ps at 300/400/500 K, one composition (16:49:17); PBE-D3 only.
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part A. Jobs: none. Cost: none.

### ID-2. Which CP2K level reproduces the RI-MP2 energy profile of E1 within 1 kcal/mol? (pending)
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
  owner's ok). Outcomes per channel: minor / not minor / inconclusive.
- Numbers: none yet.
- Reading: none yet.
- Limits: one pair per channel, 0.5 ps umbrella windows, PBE-D3, one water-poor
  composition.
- Evidence: none yet.
- Method: `docs/phase0-event-audit.md`, Part D. Jobs: none. Cost: none.
