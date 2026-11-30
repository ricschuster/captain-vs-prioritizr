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

# The check CI runs (docs lint, tracked files only)
npx --yes markdownlint-cli $(git ls-files '*.md')
```

The Python environment is declared in `analyses/pyproject.toml` with a
committed `analyses/uv.lock` (ADR 0002). Each analysis folder has a README
with its own run commands. See `CLAUDE.md` for working
rules.

## Conventions

- Conventional Commits (for example `feat: ...`, `fix: ...`, `chore: ...`,
  `docs: ...`).
- No em dashes in code, comments, docs, commit messages, or user-facing text.
- See `CLAUDE.md` for the full working rules and `docs/` for design notes and
  decision records.
