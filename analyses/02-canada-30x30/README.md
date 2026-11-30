# Hands-on step 2: Canada 30x30 conservation scenarios in prioritizr

Issue #7. Takes the three conservation scenarios of Alejo et al. 2026 [A26],
which used CAPTAIN to pick about 16,600 10 km planning units for Canada's
30x30 target, and asks: do CAPTAIN's plans meet the 10% range target for
every species, can an exact solver meet them all in the same area, and at
what cost? See `docs/design/03_comparison.md` section 7 and
`docs/design/01_captain_review.md` section 9 Q7.

## Data

Zenodo record 10.5281/zenodo.17259008 (CC BY 4.0 on the record, but the
species inputs are IUCN and BirdLife derivatives; see
`docs/design/05_data_licences.md`). Everything stays in `local-data/`; this
README reports aggregate numbers only.

Per scenario, the record holds what [A26]'s scripts fed to CAPTAIN
(`cpInputsOutputs/conSc*/`, version `V20`): planning-unit costs
(`pu_*.csv`), species presence per unit (`puvsp_*.csv`, presence only) and
CAPTAIN's output (`pusPriority*.csv`), the share of 10 replicates in which
each unit was selected. The paper's final plan is every unit whose share
exceeds 0.3 (scenarios 1 and 2) or 0.4 (scenario 3)
(`step4M_conservVisuals.R`, lines 104, 193 and 281).

| Scenario | Cost layer (lower is better) | Candidate units | Species |
|---|---|---|---|
| 1 Integrity | Low ecological integrity | 48,738 | 52 |
| 2 Carbon | Low total carbon; irrecoverable carbon cost cut tenfold | 49,893 | 52 |
| 3 Water | High surface water change; stable units cut tenfold | 49,893 | 52 |

In all three, units with a human footprint of 5 or more get the maximum cost
of 1 [A26, section 2.3].

Notes on the record:

- The conservation inputs hold 52 species; the paper reports 59 threatened
  species in total. The other 7 presumably have no units in the
  conservation candidate set (not verified).
- The released Python scripts do not exactly match the `V20` outputs:
  `step4G` reads `V30A` files, `step4I` (scenario 3) reads scenario 2's
  files, and both write `V21` or `V30A4` outputs. We take the `V20` inputs
  and outputs as the published result, as `step4M` does.
- CAPTAIN v1's `run_policy_empirical` was run with a cost budget per
  replicate (2210, 1550 and 425) and `protection_target = 0.1`. The 10
  per-replicate plans are not in the record, so only the thresholded final
  plans can be scored.

## Problem and plans

The problem is the one CAPTAIN was given: the units that hold at least one
species (CAPTAIN's environment drops the rest), the scenario's cost, and a
target of 10% of each species' range within those units. "Occurrences" is
the number of species-unit presences in a plan, the quantity CAPTAIN's
reward maximises.

| Plan | Definition |
|---|---|
| `captain` | [A26]'s final plan (thresholded selection share) |
| `prioritizr_minset` | Min cost, every target met |
| `prioritizr_matched` | Min cost, every target met, same number of units as `captain`, at least as many occurrences |
| `prioritizr_matched_notargets` | As `matched` without targets: the cheapest plan with CAPTAIN's area and occurrences |

In prioritizr 9.0.1 this is `problem(pu, spp, rij, cost_column = "cost")`
with `add_min_set_objective()`, `add_relative_targets(0.1)` and
`add_binary_decisions()`. The matched plans add
`add_linear_constraints()` for the unit count (`=`) and occurrences (`>=`),
and the no-target plan uses `add_absolute_targets(0)`. Gurobi, `gap = 0`
(ADR 0003). Plans are scored with `eval_target_coverage_summary()` and
`eval_feature_representation_summary()`. Co-benefits are means over the
selected units of the attributes in `puProcessing/pusGrid10X10kmDb.gpkg`.

## Run

Extract from the record (3.4 GB zip) at least `cpInputsOutputs/conSc1` to
`conSc3` and `puProcessing/pusGrid10X10kmDb.gpkg` into
`local-data/02-canada-30x30/zenodo/`, keeping the record's paths below
`Code - NbS and RL Zenodo/`. Then, from `analyses/`:

```bash
Rscript 02-canada-30x30/solve_prioritizr.R \
  ../local-data/02-canada-30x30/zenodo ../local-data/02-canada-30x30/out
```

About 40 s in all, most of it reading the data. Outputs in
`local-data/02-canada-30x30/out/`: `scores.csv`, `plans_<scenario>.csv`
(unit IDs, CAPTAIN's selection share and each plan),
`species_<scenario>.csv` (per-species shares; keep local),
`manifest.json`, `sessionInfo.txt`.

## Results

Run 2026-11-30, prioritizr 9.0.1, Gurobi 13.0.3, 14 threads. All 9 solves
optimal at `gap = 0`, each in 1 to 4 s.
Rerun on the workstation (Ubuntu 26.04, 24 cores, same versions) into
`local-data/02-canada-30x30/out-repro/`: all plans byte-identical and all
scores equal; only solve times differ.

| Scenario | Plan | Units | Cost | Targets met | Lowest share of a range | Occurrences |
|---|---|---|---|---|---|---|
| 1 | `captain` | 16,582 | 3,314 | 44 / 52 | 0.019 | 52,056 |
| 1 | `prioritizr_minset` | 4,307 | 360 | 52 / 52 | 0.100 | 19,777 |
| 1 | `prioritizr_matched` | 16,582 | 3,369 | 52 / 52 | 0.100 | 52,549 |
| 1 | `prioritizr_matched_notargets` | 16,582 | 3,284 | 37 / 52 | | 52,056 |
| 2 | `captain` | 16,392 | 1,338 | 43 / 52 | 0.018 | 41,637 |
| 2 | `prioritizr_minset` | 3,412 | 1,021 | 52 / 52 | 0.100 | 16,348 |
| 2 | `prioritizr_matched` | 16,392 | 1,865 | 52 / 52 | 0.100 | 43,641 |
| 2 | `prioritizr_matched_notargets` | 16,392 | 1,087 | 32 / 52 | | 41,637 |
| 3 | `captain` | 16,221 | 279 | 44 / 52 | 0.012 | 40,781 |
| 3 | `prioritizr_minset` | 3,353 | 232 | 52 / 52 | 0.100 | 16,399 |
| 3 | `prioritizr_matched` | 16,221 | 374 | 52 / 52 | 0.100 | 40,781 |
| 3 | `prioritizr_matched_notargets` | 16,221 | 178 | 33 / 52 | | 40,781 |

Co-benefit means (ecological integrity index, total carbon, irrecoverable
carbon, surface water change, human footprint, threatened species richness)
for `captain` and `prioritizr_matched` differ by under 1% in scenario 1
and under 3% in scenarios 2 and 3 on every attribute except human
footprint, which is 8%, 4% and 19% higher in the matched plans (for example
0.68 vs 0.74 in scenario 1). The two plans largely coincide: Jaccard
overlap 0.98, 0.90 and 0.82 for scenarios 1 to 3.

What this shows:

1. **CAPTAIN's plans miss the 10% target for 8 or 9 of 52 species in every
   scenario.** The paper says the scenarios guarantee "at least 10% of each
   threatened species range" [A26, sections 2.3 and 3.1] but reports no
   check. The species missed have mid to large ranges (176 to 13,663
   units), with 1.2% to 8.4% of the range covered, except one that falls
   short by a single unit. Small-range species are all met.
2. **Every target can be met in the same area.** `prioritizr_matched` meets
   all 52 targets with CAPTAIN's unit count and at least its occurrences, at
   2%, 39% and 34% more cost than CAPTAIN's plan.
3. **Most of that extra cost is the price of the targets, not of the
   solver.** Meeting every target needs 142 to 209 units of maximum cost
   (high human footprint), which the cost layer was built to avoid;
   `captain` uses 22 to 84 of them and `prioritizr_matched_notargets`
   none. So the missed targets are partly a consequence of [A26]'s cost
   design: CAPTAIN traded those species' targets for lower-pressure land.
4. **On its own trade-off CAPTAIN is short of optimal.** For the same area
   and occurrences, the cheapest plan costs 0.9%, 19% and 36% less than
   CAPTAIN's plan (scenarios 1 to 3).
5. **All 52 targets fit in about a fifth of the area.** `prioritizr_minset`
   meets every target with 3,353 to 4,307 units, at 11% to 83% of the cost
   of CAPTAIN's plan. The rest of the 30x30 area is then free for the
   co-benefit goals, which could be set as explicit targets instead of
   folded into the cost.

Caveats:

- We score [A26]'s published plans, which are a post-processing of 10
  CAPTAIN runs (thresholded selection shares), not a single CAPTAIN
  solution. The threshold is the paper's.
- CAPTAIN's reward in v1 is not reproduced exactly here; the matched plans
  use unit count, occurrences and cost as the common ground. A plan that
  beats CAPTAIN on these could still score lower on CAPTAIN's internal
  reward.
- Presence-only data and 10 km units: shares are counts of units, as in
  CAPTAIN's input. One dataset and the paper's settings; no claim about
  CAPTAIN in general.
