# Training of the new MACE model on dataset v2

**Status: approved and reading rule fixed 2026-12-31, before dataset v2 was built and before any
training or test error.** Owner, 2026-12-31 (verbatim): "ok, aprovo as 7 propostas, passa o
rascunho pra docs". Claim: `docs/claims.md` ID-7 (pending). The rule is never changed after the
test errors are seen (ADR-0017).

## Question
Does a MACE model fine-tuned on dataset v2 reproduce its PBE-D3 labels on AIMD runs and umbrella
windows it never saw, well enough to go to MLMD of the E1, E2 and E3 transfers? This measures the
model against its labels. The error of the labels themselves is Part B (ADR-0103) and adds to it.

## Decisions (owner, 2026-12-31; proposals by the agent)
| # | Choice | Decision | Why |
|---|---|---|---|
| 1 | Foundation model | `small-omat-0`; fallback MACE-MP-0 small (the published one) | the MACE guidance [G] finds OMat24 models better after fine-tuning. The published model is not tested here, so continuity is not needed. Needs MACE >= 0.3.14 |
| 2 | Recipe | naive fine-tuning with the values of [G], constant loss weights, no stage two | the published settings (lr 0.01, clip 10) are those [G] lists for training from scratch; [G] warns that stage two can destabilise a fine-tuning |
| 3 | E0s | atoms at the label level plus one constant per atom | see E0s |
| 4 | Weight of the umbrella frames | 3.0 | see Weights |
| 5 | Validation | last 200 fs of the training runs, last 3 frames of each window | see Validation split |
| 6 | Limits of the rule | 31 meV/Å (legacy) and 43 meV/Å (δ-force bias) | see Reading rule |
| 7 | DFT on MLMD frames | yes, in the MLMD protocol (closes the open point of ADR-0102) | [G]: naive fine-tuning is the least stable in long MD, and held-out errors do not show it |

[G] MACE docs, "Fine-tuning Guidance" (mace-docs.readthedocs.io, read 2026-12-31), a summary of
Tompa et al., arXiv:2606.12704. Options and defaults below were read in the MACE source, v0.3.13
and `main` (0.3.17). `mace_env` on SDumont has 0.3.15 (agent, 2027-01-01).

## Design
### Data
`runs/dataset/v2/`, built on neumann 2027-01-01 at `c131ced`: train 3987, test 843, as expected.
Checks: 54 sampled frames equal the CP2K files; no run or window in both train and test.

| Part | Train | Test |
|---|---|---|
| Legacy, 1.0-2.0 ps of each run | 2800 (300/400/500 K: 1300/1000/500) | 600 (200 each) |
| Legacy extra, 2.0-3.0 ps, every 25 fs | 287 (7 runs) | 123 (sets 5, 8, 10) |
| Umbrella E1, E2, E3 | 900 (45 windows) | 120 (δ0 = -0.40, +0.40) |

- Whole runs and whole windows are held out. The test files stay out of the training command:
  `mace_run_train --test_file` prints the test errors as soon as the training ends.
- The labels hold D3. The MLMD must not add a dispersion term.

### Validation split (from train.xyz, by time)
- Legacy: frames with t >= 2800 fs. The 2775 fs frame is dropped.
- Umbrella: steps 1400, 1450 and 1500 of each window. Step 1350 is dropped.
- Counts: train 3737, dropped 52, validation 198 (legacy 63, umbrella 135).
- The gap is 50 fs: the H force autocorrelation is -0.51 at 25 fs and 0.09 at 50 fs
  (`docs/dataset-umbrella-labels.md`).
- The legacy training frames are 2-3 fs apart, so a random split would put near-copies of training
  frames in validation (`docs/legacy-dataset.md`, point 3).
- Validation picks the checkpoint and drives the learning rate. Nothing else.
- MACE applies `config_type_weights` to the validation loss too: the umbrella frames carry 88 % of
  its weight (405 of 458.1), so they decide most of the checkpoint choice (agent, 2027-01-01).

### E0s
- The free H atom is ~1 eV too high in the label basis (journal 2026-12-30). With 230 H in 491
  atoms that is ~0.46 eV/atom of offset against the foundation model. [G] calls more than
  0.5 eV/atom of starting error the sign of an E0 mismatch.
- E0s used: the six atom energies (`runs/dataset/atom-refs-v1`; C from v1c) plus
  c = mean over train of (E_label - E_foundation)/491, with E_foundation computed with these E0s.
  Written as a JSON file and kept with the run.
- At fixed composition only the sum of the E0s matters: this equals `--E0s estimated` (MACE >=
  0.3.15) for the energy, and forces do not change. The model is then valid for this composition
  only: no energies of clusters, single molecules or other water contents.
- Check before training: starting energy error of the shifted model below 0.5 eV/atom.
  The shift makes the mean error zero, so this alone cannot show a wrong use of the E0s. The
  `Initial:` line of the MACE log must also equal the energy and force RMSE that `shift_e0s.py`
  predicts for valid.xyz (agent, 2027-01-01).

### Weights
- Loss: `weighted`, energy 10, forces 10, constant [G]. MACE squares the energy error per atom.
  At the published training errors (1.8 meV/atom, 24.9 meV/Å) the energy is 0.05 % of the loss with
  the published 1:10 and 0.5 % with 10:10. Forces dominate either way.
- `config_type_weights`: legacy 300/400/500 K = 1.0/0.8/0.3 (as published), umbrella 3.0. The
  umbrella frames then carry 47 % of the weighted frames (23 % at weight 1). Reactive frames were
  about half of the ArcaNN set (`docs/background/context-2026-11-30.md`, section 8).

### Model and optimiser (the same for every run)
| Option | Value | Source |
|---|---|---|
| `multiheads_finetuning` | False (the default is True) | [G], single system |
| `lr`, `ema_decay`, `clip_grad`, `weight_decay` | 1e-3, 0.999, 1.0, 0 | [G], naive |
| `ema` | on | `ema_decay` has no effect without it |
| `batch_size`, `valid_batch_size` | 2, if it fits in the GPU | MACE docs example; timing job. Published training: 10 ran out of memory, 4 ran (V100, 32 GB). `valid_batch_size` defaults to 10 |
| `scheduler_patience` | 5 | the default, 50, allows at most two learning-rate drops in 130 epochs |
| `max_num_epochs`, `patience` | 130, 20 | 130 x 3737 = the published frame passes (200 x ~2,500). On one GPU, MACE 0.3.15 logs "Stopping optimization" at `patience` and goes on: every run takes the 130 epochs, and the best checkpoint is kept (source and the owner's `pb` logs, 2027-01-01) |
| `default_dtype` | float64 | as published |
| `energy_key`, `forces_key` | energy, forces | must be given: the defaults are REF_energy, REF_forces |
| `seed` | 1, 2, 3 | seed 1 goes to MLMD, fixed now; 2 and 3 give the spread |

The three seeds share the starting weights and the data, so their spread is a lower bound of the
model uncertainty.

## Reading rule (fixed 2026-12-31)
**Quantities**, on the test set of v2, for each seed; error = model - label.
1. Force RMSE over components, per config_type and per element.
2. Energy, per config_type: raw RMSE, and standard deviation of the error, in meV/atom and in eV per
   cell, next to the standard deviation of the labels.
3. **δ-force bias** b of each test window: mean over its 20 frames of the error of
   F_δ = F_H · g/|g|², g = ∇_H δ, δ = d(D-H) - d(A-H). Pairs as in `docs/phase0-event-audit.md`,
   Part C (0-based indices); distances by minimum image. SE = standard deviation (n - 1) of the
   means of 5 blocks of 4 consecutive frames, divided by √5.
4. For each channel, mean energy error at δ0 = +0.40 minus at -0.40, in kcal/mol: a first-order
   estimate of the free-energy error between the windows. Reported, no verdict (too noisy).

**Verdict**, on seed 1. If its training aborts or diverges, the next seed takes its place, decided
from the training log and the validation set, before the test set is read. The legacy force RMSE is
pooled over every component of the 723 legacy test frames.
- **adequate**: legacy force RMSE <= 31 meV/Å, and |b| + 2 SE <= 43 meV/Å in
  all six test windows;
- **not adequate**: legacy force RMSE > 31 meV/Å, or |b| - 2 SE > 43 meV/Å in any window;
- **inconclusive** otherwise.

**Why these limits.**
- 31 meV/Å is the published test error (SI, S2.1), on frames of the same three runs.
- 43 meV/Å is 1 kcal/mol per Å: a bias of one sign along a 1 Å path shifts the profile by 1 kcal/mol,
  half of the Part B tolerance.
- Energy has no limit. Within one temperature the labels vary by 1.4-2.8 meV/atom (train side,
  2026-12-31), so the published 1.9 meV/atom says little by itself. It is 0.93 eV per cell, and
  1 kcal/mol is 0.09 meV/atom.

**Limits of the test.** One pair per channel. b uses DFT-sampled geometries, so it is a diagnostic
and not the free-energy error. No unstable or unseen configuration is tested.

**The test set is read once**, after the three trainings and with the evaluation script committed.
A change after that is a new model version, a new claim, and needs new test data.

## After this protocol (own document, before its data)
1. Stability: NVT MLMD at 300 and 400 K, and close-contact scans.
2. Umbrella MLMD on the same 51 windows against the AIMD profile (Part D). The AIMD ran at 400 Ry
   and the labels at 650 Ry: the comparison carries that difference.
3. DFT on MLMD frames (decision 7); number of frames and criterion fixed there.

## How to run (SDumont; every job asks first)
1. MACE and partition limits: `configs/machines/sdumont.yaml`. `small-omat-0`:
   `data/foundation/mace-omat-0-small.model` on SDumont (release `mace_omat_0` of ACEsuit/mace-mp,
   ASL licence, downloaded 2027-01-01, owner ok), sha256
   `0abfde07862cf1e93b8b4d03cb702f29ce9c344ff2fc4de2ec0d7166d6c113a5` (= the GitHub digest).
2. Copy `v2`, `atom-refs-v1`, `atom-refs-v1c` and `atom-refs.sha256` from `runs/dataset/` (neumann ->
   laptop -> SDumont); `sha256sum -c` on `v2/sha256sums.txt` and on `atom-refs.sha256`.
3. Scripts in `src/train/`, tested in `src/train/tests/`; usage in each header. `split_train.py`
   (validation; done 2027-01-01, `runs/train/v1/data`); `make_train_job.py eval`, the foundation
   model on both files (GPU job), then `shift_e0s.py` on the login node; `eval_model.py` on the
   `eval_configs` output of each seed (the quantities and verdict above).
4. Timing job: `make_train_job.py train --seed 1 --epochs 1`, the seed job itself stopped after one
   epoch, on `sequana_gpu` (`_dev` stops at 20 min). It gives the memory, the time per epoch and the
   `Initial:` line, which must equal the one `shift_e0s.py` prints. It is a benchmark, exempt from
   the reading rule. Its cost estimate goes to the owner. The published training took ~7.7 min per
   epoch of 2464 frames (one V100, batch 4). At that rate, 3737 frames take ~12 min per epoch, 130
   epochs ~25 h.
5. Three trainings in `runs/train/v1/seed-<n>/` (`make_train_job.py train --seed <n>`; options in
   `configs/train/v1.yaml`): clean tree, commit recorded, same GPU type, one job each within the
   4-day limit. No `--restart_latest`: MACE restarts from the best checkpoint and forgets its loss.
6. Evaluation, once. Register in `results/`, fill ID-7.

## Results
None yet.
