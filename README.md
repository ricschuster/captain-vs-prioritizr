# captain-vs-prioritizr

Learning about [CAPTAIN](https://www.captain-project.net/) (Conservation Area
Prioritization Through Artificial INtelligence) and how it compares with
[prioritizr](https://prioritizr.net/), to help the prioritizr team decide
whether CAPTAIN is worth deeper engagement (features, interoperability,
benchmarks or collaboration). See `docs/design/00_project_brief.md` for the
full brief.

## Status

Desk reviews of both tools and a conceptual comparison are done, and the
analysis stack is chosen. Next up is the hands-on comparison. Open GitHub
issues track the work; the latest file in `docs/handoffs/` gives the
current state.

## Findings so far

These come from reading the papers and code and from one small run of
CAPTAIN's shipped example. They are preliminary until the hands-on steps
below test them. Details and sources are in `docs/design/03_comparison.md`.

1. **The tools answer different questions.** prioritizr finds a provably
   optimal (or gap-bounded) static selection with integer linear
   programming. CAPTAIN trains a reinforcement-learning policy that protects
   sites step by step and scores it in a simulator of biodiversity change.
2. **Where they overlap, exact optimisation wins on current evidence.** On
   CAPTAIN's own toy data and static objective, prioritizr with Gurobi finds a
   proven optimum of 1.0 (all 30 targets met at zero cost) in seconds, and a
   simple greedy rule scores 0.990, against 0.739 to 0.934 for the trained
   CAPTAIN plan (one dataset, one seed; `analyses/01-static-toy/`).
   CAPTAIN's published comparisons are against Marxan, never against an
   exact solver. On a published case, Canada 30x30 (Alejo et al. 2026),
   CAPTAIN's plans miss the 10% range target for 8 or 9 of 52 species in
   each scenario. prioritizr meets all 52 in the same area, at 2% to 39%
   more cost, mostly because the targets need high-footprint land that the
   cost layer penalises. Within CAPTAIN's own area and occurrences, the
   optimal plan is 1% to 36% cheaper than CAPTAIN's
   (`analyses/02-canada-30x30/`).
3. **The dynamic advantage is not yet shown.** CAPTAIN v3's simulator is
   deterministic with known future layers, so an adaptive policy has no
   information advantage over a schedule computed up front. This is an
   inference from the code and still needs testing. The real gap in
   prioritizr looks like nonlinear outcome dynamics, not time as such.
4. **CAPTAIN's lasting value is its framing**: sequential decisions,
   outcome-based objectives and the value of information (monitoring),
   rather than its optimiser.
5. **Licence limits reuse.** CAPTAIN is CC BY-NC-ND 4.0, which allows
   evaluation through exchanged files but not reuse of its code in
   prioritizr.

## Plan

The order and reasons are in `docs/design/03_comparison.md` section 7.

1. Static toy rebuild: reproduce CAPTAIN's toy problem in prioritizr and
   score both tools on the same objective (#4). In parallel, check data
   licences (#5, done: `docs/design/05_data_licences.md`).
2. Design note for a fair dynamic test in CAPTAIN's simulator, including a
   stochastic variant (#6).
3. Static comparison on a published case, Canada 30x30 (#7).
4. Dynamic comparison: CAPTAIN's learned policy against rolling-horizon
   re-solves with prioritizr (#8).
5. Decide whether and when to contact the CAPTAIN authors (#9).
6. Write the recommendation for the prioritizr team (#10).

## Stack

Python 3.12 with `uv` for CAPTAIN v3.0.0rc1, installed unmodified, with
CPU-only torch on the laptop and CUDA torch on the workstation GPU for
reported CAPTAIN training, with every reported evaluation episode on CPU; R 4.6 with prioritizr 9.0.1 (Gurobi default solver, HiGHS as
an optional open-source check). The two exchange GeoTIFF and CSV files. See
`docs/decisions/0002-analysis-stack.md`, `0003-gurobi-default-solver.md`,
`0004-gpu-training-for-captain.md`, `0005-cpu-evaluation.md` and the Setup section of
`CONTRIBUTING.md`.

## Repository layout

- `docs/design/`: project brief (`00`), CAPTAIN review (`01`), prioritizr
  review (`02`), comparison (`03`), and supporting `review-notes/`.
- `docs/decisions/`: Architecture Decision Records (ADRs).
- `docs/handoffs/`: session handoffs.
- `CLAUDE.md`: working rules and durable context for Claude Code sessions.
- `.github/`: issue forms, PR template and CI.
- `scripts/bootstrap-repo-settings.sh`: one-time repo settings setup.
- `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `LICENSE`.
- `local-data/` (gitignored): analysis inputs and outputs.

## License

GNU General Public License v3.0.
