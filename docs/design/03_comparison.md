# 03 Comparison: CAPTAIN and prioritizr

Status: draft, 2026-11-30. Conceptual comparison built from
[`01_captain_review.md`](01_captain_review.md) and
[`02_prioritizr_review.md`](02_prioritizr_review.md). It adds no new sources:
every factual claim points back to those reviews or their notes in
[`review-notes/`](review-notes/), where the primary citations (papers, docs,
`file:line`) live. Bracketed keys such as [S22] are defined in
`review-notes/captain_literature.md`; [R8] and similar in
`review-notes/prioritizr_literature.md`.

Updated 2026-11-30 with the first hands-on results: the static toy rebuild
(`analyses/01-static-toy/`) and Canada 30x30 (`analyses/02-canada-30x30/`).
Those two READMEs are the sources for the numbers quoted from them. The
dynamic comparison (design in [`06_dynamic_test.md`](06_dynamic_test.md))
and the recommendation (brief, MVP item 4) come later.

## Summary

1. **They answer different questions.** prioritizr answers "which set of
   sites best meets these representation goals, given this snapshot and
   budget?" with a proof of optimality or a stated gap. CAPTAIN answers "which
   rule for protecting sites step by step does best on this simulated outcome
   over time?" and offers no guarantee. Most comparisons in the literature
   blur this; ours should not.
2. **Where they overlap, prioritizr wins on the evidence we have.** On the one
   static problems we ran, exact solutions beat CAPTAIN's plans. On
   CAPTAIN's own toy objective, prioritizr proves an optimum of 1.0 in
   seconds, and a greedy rule reaches 0.990, against 0.739 to 0.934 for the
   trained CAPTAIN plan. On a published case, Canada 30x30 [A26], CAPTAIN's
   plans miss the 10% range target for 8 or 9 of 52 species in each
   scenario. prioritizr meets all 52 in the same area, at 2% to 39% more
   cost, because the targets need high-footprint units the cost layer
   penalises. At CAPTAIN's own area and occurrences, the optimal plan is 1%
   to 36% cheaper. CAPTAIN's published wins are over Marxan, which itself
   lost to greedy in the same paper; ours are the first comparisons with an
   exact solver that we know of.
3. **CAPTAIN's real contribution is the framing, not the optimiser.**
   Sequential decisions, outcome-based objectives after simulated dynamics,
   and value-of-information experiments are things prioritizr cannot express
   today. The authors' own PPO follow-up [QO26] finds that decision
   granularity, not the learning algorithm, drives the gains, which points
   the same way.
4. **v3 removes the main argument for learning a policy.** CAPTAIN v3's
   simulator is deterministic, with known future layers and no observation
   error. With nothing revealed over time, an adaptive policy has no
   information advantage over a precomputed schedule. The v3 problem is a
   deterministic, nonlinear, multi-period optimisation, and rolling-horizon
   or multi-period exact methods are natural competitors (our inference from
   `captain_code.md` section 3.1; not tested yet).
5. **The decisive test is still open.** Does a learned CAPTAIN policy beat a
   rolling-horizon prioritizr re-solve, scored in CAPTAIN's own simulator?
   That experiment is cheap with existing tools in both packages and is the
   proposed core of the hands-on phase.
6. **The licence limits engagement beyond benchmarking.** CC BY-NC-ND 4.0, a
   private upstream and one developer rule out porting or vendoring code into
   GPL-3 prioritizr. Using CAPTAIN as an unmodified, separately installed
   evaluator is probably fine but needs checking.

## 1. Side by side

| Dimension | prioritizr 9.0.x | CAPTAIN v3 (3.0.0rc1) |
|---|---|---|
| Problem class | Static MILP | Sequential decision problem in a simulator, solved by policy search |
| Solution method | Exact branch and bound (Gurobi, CPLEX, CBC, HiGHS, SYMPHONY) | Natural evolution strategies over a 241-weight per-cell MLP |
| Quality guarantee | Optimal or within a reported gap | None; judged empirically |
| Decision unit | Set of planning units (binary, proportion, semicontinuous, zones) | Top-k cells per time step; output is a sequence and a ranking |
| Time | None; manual re-solve loop | Explicit time steps with protection feeding back into dynamics |
| Dynamics | None; future layers only as extra features | Deterministic population model: dispersal, growth, carrying capacity from SDM and disturbance; future layers interpolated linearly |
| Effect of protection | Counts toward representation | Removes disturbance in the cell (the only mechanism) |
| Objectives | About 9 linear or linearisable objectives; multi-objective since 9.0.0 | Any computable reward; 7 built-in (risk-class change, cost, protected share vs target, worst species, value, overlap, connectivity) |
| Targets | Per feature; about 19 automatic target methods | One relative target shared by all species |
| Budget | Hard, in cost units | Hard, in cell count; cost only as a reward penalty |
| Constraints | Locked in/out, linear, contiguity, neighbour, bounded, and more | Locked-out cells and existing PAs only |
| Spatial penalties | Boundary, connectivity, asymmetric connectivity, linear | Edge effects in the simulator; ECA connectivity reward |
| Planning units | Raster, vector, tabular | Regular raster only; distances in cell units |
| Extra inputs | None beyond features and costs | Per-species growth, disturbance sensitivity, status, suitability threshold, disturbance layers |
| Uncertainty | robust.prioritizr (chance constraints, CVaR over scenarios) | v1 stochastic simulator; v3 deterministic; CVaR in the PPO preprint |
| Reproducibility | Deterministic given solver and settings | Approximate; same-seed runs diverged from epoch 5 |
| Runtime on toy scale | Seconds to minutes to proven optimum | Minutes of training; tens of hours on realistic problems [QO26] |
| Licence | GPL-3 | CC BY-NC-ND 4.0 |
| Maturity | Since 2016, about 16k CRAN downloads a year | Release candidate (Nov 2026), single developer, private upstream |

Sources: 01 sections 2, 4, 5; 02 sections 2, 3, 6; `captain_code.md`
sections 3 and 8.

## 2. Formulation and objectives

**prioritizr** fixes the problem first (objective, targets, constraints,
penalties) and then finds the best solution to exactly that problem. The
problem is the user's statement of intent, and the solver's job is purely
search.

**CAPTAIN** fixes a family of decision rules (rank cells by a small network of
13 per-cell summary features) and searches for the member of that family with
the highest simulated reward. The rule never sees species identities, so
complementarity has to emerge from aggregate features
[`policy_network.py:22-107`, via 01 section 2].

Consequences:

- **Expressiveness cuts both ways.** CAPTAIN can optimise nonlinear,
  outcome-based rewards that prioritizr cannot write down (extinction-risk
  class change after 50 steps of simulated dynamics). prioritizr can enforce
  per-feature targets, monetary budgets, contiguity and boundary penalties
  that CAPTAIN can only approximate with reward weights or cannot express.
- **Two CAPTAIN rewards are already linear programs in the static case.**
  `CalcRewardProtectedPopulation` is weighted minimum shortfall with one
  relative target; `CalcRewardWorstSpecies` is a soft max-min close to
  `add_min_largest_shortfall_objective()` [01 section 2]. For these, a static
  CAPTAIN run is a heuristic for a problem prioritizr solves exactly. Our
  static benchmark confirms the gap is real (01 section 5).
- **The policy class can be the bottleneck.** A ranking rule over aggregate
  features may not contain the optimal set for complementarity-driven
  problems. Greedy marginal gain, which does track complementarity, reached
  0.990 in one second; CAPTAIN at 150 epochs reached 0.934 [01 section 5].
  This is one dataset and one seed, so it is suggestive, not conclusive.

## 3. Time, dynamics and uncertainty

This is the only dimension where CAPTAIN does something prioritizr has no
built-in answer for, so it deserves care.

**What CAPTAIN models.** Protection in step t changes carrying capacity, which
changes populations in step t + 1, which changes the features the policy sees.
Threats, costs and suitability can shift over time through future layers.
Outcomes are scored after the dynamics, not at selection time [01 section 2;
`captain_code.md` section 3.1].

**What prioritizr offers.** A static snapshot. Sequential planning is a
manual loop (update data, lock in what is protected, re-solve with the
period's budget), myopic but optimal at each step. `eval_rank_importance()`
already contains the compile-once, lock-in, warm-start machinery such a loop
needs [02 sections 2 and 4]. robust.prioritizr handles uncertainty as
scenarios to be robust against, not as sequential decisions [R5].

**Three distinctions that matter for a fair comparison:**

1. **Dynamic vs adaptive.** A plan can be dynamic (decisions spread over
   time) without being adaptive (decisions conditioned on new information).
   Adaptivity only pays when something is revealed over time. v1 had
   stochastic dynamics and monitoring with detection error, so adaptivity
   could pay there. v3 has neither: dynamics are deterministic and future
   layers are known in advance [`captain_code.md` section 3.1]. In v3, the
   best open-loop schedule is as good as the best adaptive policy.
2. **Deterministic multi-period problems are within reach of MILP.** For
   known trajectories, a time-indexed formulation with `x[j, t] >= x[j, t - 1]`
   and per-period budgets is standard (Alagador et al. 2014). What MILP cannot
   capture exactly is CAPTAIN's nonlinear population model (growth, clamping
   to carrying capacity, mortality above it). So the honest gap is "nonlinear
   outcome dynamics", not "time" [02 sections 1, 4, 6].
3. **The published dynamic baseline was not dynamic.** In S22 Marxan was
   solved once at step 3 and its units released one per step, while CAPTAIN
   re-observed every step. That comparison confounds a learned policy with
   access to fresh data [01 section 3]. A rolling-horizon exact re-solve with
   the same observations is the missing baseline. Meir et al. 2004 found
   simple sequential rules competitive with optimal static plans, so a myopic
   prioritizr loop should be expected to be strong [02 section 1].

## 4. Data inputs and outputs

**Inputs.** Both take per-feature rasters and a cost layer, and map one to
one on a regular grid: cost to `costs`, feature rasters to `sdms` (scaled to
[0, 1]), locked-out to `action_mask`, locked-in to the initial protection
matrix [`captain_code.md` section 8]. CAPTAIN additionally needs species
traits (growth rate, disturbance sensitivity, conservation status, minimum
suitability) and disturbance layers. These are rarely available; S22 imputed
many of them, and results depend on them [01 section 7]. A comparison on
prioritizr-native data must invent or source these traits, and their
influence should be tested.

**Outputs.** prioritizr returns a solution (set) plus evaluation and
importance tools; ranks come from `eval_rank_importance()`. CAPTAIN returns a
protection raster, the time step at which each cell was protected, and a rank
of every eligible cell per decision [01 section 2]. Either tool's plan can be
read by the other: a CAPTAIN raster goes straight into prioritizr's
`eval_*_summary()` functions (we checked the input path with a random raster),
and a prioritizr solution can be loaded as CAPTAIN's initial protection and
run through its simulator [02 section 5; `captain_code.md` section 8]. This
two-way evaluation is the cheapest fair benchmark design.

## 5. Performance and scale

- **Static solve time.** Seconds on toy problems for prioritizr; the solver
  benchmark vignette goes to 606,180 planning units, with Gurobi and CPLEX
  fastest and open-source solvers much slower on hard formulations [R9].
  CAPTAIN v3 trained for 2 to 6.5 minutes on 58,315 cells and still trailed
  greedy; the 2026 preprint reports tens of hours on realistic problems
  [01 sections 5 and 7].
- **Inference.** Once trained, a CAPTAIN policy applies quickly and can be
  re-run as data change, which is its practical selling point. prioritizr has
  no trained artefact; each new snapshot is a new solve. For large problems
  with many re-solves, this could favour CAPTAIN, but only if the learned
  policy transfers, which S26-GCB reports is weakest outside the training
  region [01 section 3].
- **Defaults matter in any benchmark.** prioritizr solvers default to
  `gap = 0.1`; CBC returned a solution 10.4% above optimum at that setting in
  our test. Benchmarks must use `gap = 0` or report the gap [02 section 5].
  CAPTAIN's example uses 40 epochs; quality kept improving at 150 [01
  section 5]. Both tools should be run with documented, tuned settings.

## 6. Software, licence and maintenance

| | prioritizr | CAPTAIN v3 |
|---|---|---|
| Tests and CI | 1,206 test blocks; CI on four OSes; commercial solvers excluded from CI | 391 tests, 82% coverage; ruff, mypy, pytest on Python 3.11 to 3.13 |
| Contributors | Mostly one (Hanson); public development | One; public snapshots of a private repo |
| API stability | 9.0.0 renamed objectives | Three separate code bases (v1, v2, v3) with separate APIs |
| Distribution | CRAN | git tag; import name clashes with an unrelated PyPI package |
| Licence | GPL-3 | CC BY-NC-ND 4.0; authors list a company affiliation and invite commercial licensing |

Both have a low bus factor. The licence is the asymmetric constraint: GPL-3
prioritizr cannot include, port or ship modified CAPTAIN code, and the
"NonCommercial" clause leaves NCC and consultancy use unclear (not legal
advice) [01 section 4].

## 7. What this means for the next phases

### Where each tool fits

- **Use prioritizr** for static plans with explicit targets, monetary budgets,
  spatial constraints and penalties, vector or tabular planning units, and any
  setting where a defensible, reproducible, provably good answer matters
  (for example, regulatory or funding decisions).
- **CAPTAIN is worth considering** for exploratory, simulation-based questions
  where the outcome of interest is population persistence over time, and the
  user has or can defend the trait and dynamics parameters: timing of
  acquisition under changing threats, value of monitoring, objective
  trade-offs over time.
- **Neither** currently offers a defensible optimum for stochastic, adaptive
  planning at planning-unit scale. That problem is intractable exactly, and
  RL gives no guarantee [02 section 6].

### Comparisons that are fair, and ones that are not

| Comparison | Fair? | Why |
|---|---|---|
| Static plan on a shared linear objective (min shortfall, max-min) | Yes, as a check of CAPTAIN's optimiser | Same problem, but not CAPTAIN's design target; say so |
| Each tool's plan scored in the other's metric | Yes | Shows what each objective buys under the other's view of success |
| CAPTAIN learned policy vs rolling-horizon prioritizr re-solve, same simulator, same observations | Yes, and the key one | Isolates "learned policy" from "fresh data" |
| CAPTAIN vs one-shot prioritizr in a dynamic simulator | Partly | Static vs sequential; useful as a lower bound only |
| prioritizr target attainment vs CAPTAIN on CAPTAIN's risk metric alone | No | Each scored on a goal the other did not pursue |

### Proposed hands-on plan (input to the stack ADR)

1. **Static, CAPTAIN toy problem.** Done (#4, `analyses/01-static-toy/`).
   prioritizr with Gurobi at `gap = 0` proves an optimum of 1.0 in 7 s; the
   Python MILP's 0.9999 reflected its 1e-4 gap. Plans score the same in
   both tools to 2e-16.
2. **Static, a published case.** Done for Canada 30x30 [A26] (#7,
   `analyses/02-canada-30x30/`); results in the summary, point 2. Data
   licences checked first (#5, [`05_data_licences.md`](05_data_licences.md)).
   Madagascar trees [S22-Z] remains the fallback case.
3. **Dynamic, CAPTAIN's simulator.** Policies: CAPTAIN learned, one-shot
   prioritizr, rolling-horizon prioritizr re-solved each step, greedy, random,
   no protection. Score on CAPTAIN's rewards and on target attainment over
   time. Report seeds, epochs and solver gaps. Because v3 is deterministic,
   also consider re-enabling stochasticity (v3's optional stochastic data
   class, or v1) so adaptivity has something to exploit; otherwise the test
   favours open-loop methods by construction.

This implies Python for CAPTAIN and the simulator loop, with prioritizr
called from R. Settled in
[`../decisions/0002-analysis-stack.md`](../decisions/0002-analysis-stack.md).

### Sequencing and why (agreed 2026-11-30)

Principle: get one end-to-end result on the cheapest problem before
committing to the expensive dynamic study.

1. Housekeeping: merge open PRs, upgrade local prioritizr to 9.0.1 (done
   2026-11-30).
2. Stack ADR, kept small: Python drives CAPTAIN, R does prioritizr solving
   and scoring, GeoTIFF and CSV files between them, versions pinned, data in
   `local-data/` (done: ADR 0002).
3. Static toy rebuild (hands-on step 1). Mostly a pipeline check:
   prioritizr at `gap = 0` must reproduce the Python MILP, CAPTAIN's plan
   must score the same in both tools, and the file formats get fixed here,
   where errors are cheap. Done: the optimum is 1.0 (the MILP's 0.9999 was
   its gap), and scores agree to 2e-16.
4. In parallel with 3: check the licences of CAPTAIN's toy data and the
   Canada 30x30 Zenodo record (10.5281/zenodo.17259008). They decide whether
   derived data can be committed and whether hands-on step 2 can be public.
   Done: `05_data_licences.md`.
5. Before building the dynamic test: a one-page design note in
   `docs/design/` fixing policies, metrics, seeds and epochs, and whether to
   use v3's deterministic simulator, a stochastic variant, or both. Leaning:
   both, deterministic first because it is cheaper, since deterministic runs
   alone cannot show whether adaptivity helps (section 3). Done:
   `06_dynamic_test.md` (deterministic first, then our own stochastic
   variant, since v3's resets every step).
6. Static published case (hands-on step 2): Canada 30x30 over Madagascar,
   because it is NCC-relevant and a recent independent CAPTAIN application.
   Done.
7. Contact the CAPTAIN authors only after 3 and 6 give concrete results; a
   joint benchmark offer is more credible with evidence, and the
   NonCommercial question can go in the same message.
8. Defer prioritizr helpers (ranking evaluation, rolling-horizon workflow)
   until the dynamic results: whether the rolling-horizon loop is a strong
   baseline is exactly what decides whether that helper is worth building.

Skipped for now: filing prioritizr issues for the two minor bugs and the
Beyer et al. 2016 volume typo found in the review (02 section 3).

### Preliminary reading for the recommendation

Not a decision; the hands-on phase should confirm or overturn it.

- **Ignore:** not justified. The sequential, outcome-based framing is a real
  gap in prioritizr's scope, and CAPTAIN is gaining applications (A26 is
  Canadian).
- **Watch:** the minimum.
- **Borrow ideas:** likely the main value. Candidates in order of effort: a
  ranking evaluation helper, a rolling-horizon workflow helper modelled on
  `eval_rank_importance()`, and a deterministic multi-period formulation
  [02 section 4].
- **Interoperate:** feasible at the file level (rasters in, rasters out) and
  as a two-way evaluation harness; code-level integration is blocked by the
  licence.
- **Collaborate:** a joint benchmark with the CAPTAIN authors would be the
  most credible way to settle the dynamic question, and their ERL perspective
  already cites prioritizr [S26-ERL]. Steps 1 and 2 now give concrete
  results to bring (#9). The Canada 30x30 result also concerns an
  independent group [A26], whose stated 10% guarantee does not hold for
  their published plans.

## 8. Open questions carried forward

1. Does a learned policy beat a rolling-horizon exact re-solve in CAPTAIN's
   simulator, deterministic and stochastic?
2. How sensitive are CAPTAIN priorities to imputed traits, seeds and ES
   hyperparameters?
3. Is CAPTAIN's per-dataset training the intended workflow, or is transfer
   still supported (and how well does it work)?
4. Does "NonCommercial" cover NCC use, and would the authors allow a
   benchmark harness or relicense?
5. Would a prioritizr extension (rolling horizon, multi-period) cover most of
   CAPTAIN's use cases at a fraction of the runtime?
