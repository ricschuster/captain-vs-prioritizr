# 0005 Evaluation episodes run on CPU

## Status

Accepted (2026-11-30). Supersedes the "evaluation" part of point 1 of
`0004-gpu-training-for-captain.md`: reported CAPTAIN training still runs on the GPU,
but every reported evaluation episode, for CAPTAIN weights and for the
comparison policies, runs the simulator on CPU. The rest of ADR 0004
stands.

## Context

The deterministic dynamic test (`docs/design/06_dynamic_test.md`) scores
each comparison policy on one episode, which is only valid if a rerun gives
the same episode. During the cost-penalty sweep (2026-11-30), three runs
of `rh_rep_hc` with the simulator on the GPU (`evaluate.py --device cuda`,
then the default) gave three totals: -8.0528, -8.0533 and -8.0554.

- The prioritizr solve is deterministic: one saved step problem solved
  three times by `solve_step.R` gave the same plan, byte for byte.
- The simulator on the GPU is not bitwise reproducible: with identical
  plans at steps 0 and 1, the population layer passed to step 2 differed
  between two runs by up to 4.8e-7 (float32 rounding, values up to 98.5).
  The gap-0 solve of a min-shortfall problem then picked a different
  optimal plan, and the episodes diverged.
- On CPU, two runs of `rh_rep_hc` matched exactly (-8.050716, same plan
  hash), and CAPTAIN seed 1's weights scored -7.157336 twice with the same
  hash, equal to their GPU score.
- `rh_loss_hc` happened to reproduce exactly on the GPU; CAPTAIN's
  argmax-based actions also absorb such rounding. The policies most exposed
  are those whose step problem has near-ties, which a gap-0 solver breaks
  by tiny differences in its input.

The size of the effect (about 0.005 in total reward) is small next to the
differences being reported, but an unreproducible single episode is not a
sound basis for a deterministic comparison, and CPU evaluation costs little:
an episode's time is dominated by the R solves, not by the simulator.

## Decision

1. **Every reported evaluation episode runs on CPU** (`evaluate.py
   --device cpu`, now the default), for trained CAPTAIN weights and for
   all comparison policies alike, so every policy is scored by the same
   simulator build.
2. **Training is unchanged:** reported CAPTAIN training runs on the GPU
   (ADR 0004 point 1), where it was checked to be seed-reproducible.
   Weights trained on the GPU are evaluated on CPU.
3. **Reproducibility check:** a reported deterministic result is rerun
   once, and its plan hash must match.
4. Evaluation outputs made on the GPU before this decision
   (`local-data/03-dynamic/smoke*/`, `sweep-det/`) are superseded and are
   not reported.

## Consequences

- Deterministic results are reproducible bit for bit on this machine, and
  anyone can rerun the evaluations without an NVIDIA GPU.
- The CPU check of ADR 0004 point 5 becomes simpler: CPU- and GPU-trained
  weights are scored on the same CPU simulator.
- The stochastic stage also evaluates on CPU. Its per-episode cost is
  dominated by R solves, so the change does not alter its budget much.
- If a future GPU evaluation is wanted for speed, it needs PyTorch's
  deterministic mode checked first, and a new ADR.
