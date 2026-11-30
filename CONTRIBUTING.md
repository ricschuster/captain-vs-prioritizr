# Contributing

Feedback, bug reports, and ideas are welcome through GitHub issues.

The workflow is:

1. Branch from `main` (one short-lived branch per change).
2. Keep changes small and focused.
3. Run the project checks locally before pushing (format, lint, tests, build).
   See the Setup section below for the exact commands once they are defined.
4. Open a pull request into `main`. CI must pass before merge.

## Setup

The stack is recorded in `docs/decisions/0002-analysis-stack.md`. Most
changes are docs only and need just Node (for markdownlint). Analyses need
Python and R as well.

Prerequisites: git, Node (for `npx`), `uv`, R 4.6, and for analyses the
Gurobi (licence plus the R package `gurobi`, the default solver, ADR 0003);
HiGHS (R package `highs`) is only needed for the optional open-source check.

```bash
# R side: prioritizr from CRAN (the gurobi R package ships with Gurobi itself)
Rscript -e 'install.packages(c("prioritizr", "highs", "terra", "sf"))'

# Python side: CAPTAIN v3 at the pinned tag (from analyses/uv.lock), CPU-only
# torch, in a venv under local-data/. A source checkout is also needed, because
# the analyses load CAPTAIN's example scripts, which are not in the package.
git clone https://github.com/captain-project/captain3.git local-data/src/captain3
git -C local-data/src/captain3 checkout v3.0.0rc1
(cd analyses && UV_PROJECT_ENVIRONMENT="$PWD/../local-data/venv-analyses" uv sync --frozen)

# GPU machine only (ADR 0004): CUDA 12.8 torch for reported CAPTAIN runs.
# Run scripts with local-data/venv-gpu/bin/python or `uv run --no-sync`.
(cd analyses && UV_PROJECT_ENVIRONMENT="$PWD/../local-data/venv-gpu" uv sync --frozen --no-default-groups --group cu128)

# The check CI runs (docs lint, tracked files only)
npx --yes markdownlint-cli $(git ls-files '*.md')
```

The Python environment is declared in `analyses/pyproject.toml` with a
committed `analyses/uv.lock` (ADR 0002), with the torch build chosen by
a dependency group: `cpu` by default, `cu128` for the GPU (ADR 0004). Each analysis folder has a README
with its own run commands. See `CLAUDE.md` for working
rules.

The analysis READMEs read the CAPTAIN source and toy data from
`local-data/2026-11-27-review/` (`src/captain3/`, `data/toy/`), the copy
made in the review. On a machine without that folder, clone CAPTAIN there
instead of `local-data/src/captain3`, or pass the clone's path to
`--captain-src`.

### Another machine

`local-data/` is not in git, so a second machine (for example a
workstation for CAPTAIN training) needs:

1. The same versions as the reference machine: R 4.6.1, prioritizr 9.0.1,
   Gurobi 13.0.3 with its bundled R package
   (`$GUROBI_HOME/R/gurobi_13.0-3_R_4.6.0.tar.gz`, installed with
   `R CMD INSTALL`), and `uv` (the lockfile pins Python 3.12 and torch).
   Record the machine in each run's manifest (ADR 0002 point 6).
2. A Gurobi licence. A WLS licence file (`~/gurobi.lic`, or the path in
   `GRB_LICENSE_FILE`) works on any machine; copy it outside the repo and
   never commit it.
3. A copy of `local-data/` without the venvs (rebuild them with
   `uv sync --frozen`, and on a GPU machine the `cu128` venv, as above). On a
   desktop session, set `MPLBACKEND=Agg` for CAPTAIN's scripts, or
   matplotlib may pick the Tk backend and crash.
4. A check that it reproduces: rerun steps 1 and 2 (about 2 minutes in
   all, per their READMEs) into new output folders and compare the score
   CSVs with the copied ones. Objective values should match to solver
   tolerance.

## Conventions

- Conventional Commits (for example `feat: ...`, `fix: ...`, `chore: ...`,
  `docs: ...`).
- No em dashes in code, comments, docs, commit messages, or user-facing text.
- See `CLAUDE.md` for the full working rules and `docs/` for design notes and
  decision records.
