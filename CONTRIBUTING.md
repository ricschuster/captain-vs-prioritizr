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
solvers HiGHS (R package `highs`) and optionally Gurobi.

```bash
# R side: prioritizr from CRAN plus solvers
Rscript -e 'install.packages(c("prioritizr", "highs", "terra", "sf"))'

# Python side: CAPTAIN v3 at the pinned tag, CPU-only torch
git clone https://github.com/captain-project/captain3.git local-data/src/captain3
git -C local-data/src/captain3 checkout v3.0.0rc1
uv venv --python 3.12 local-data/venv
VIRTUAL_ENV=local-data/venv uv pip install \
  --index-url https://download.pytorch.org/whl/cpu "torch==2.10.0"
VIRTUAL_ENV=local-data/venv uv pip install "local-data/src/captain3" highspy

# The check CI runs (docs lint, tracked files only)
npx --yes markdownlint-cli $(git ls-files '*.md')
```

Once the first hands-on script lands, the Python environment moves to a
`pyproject.toml` and `uv.lock` under `analyses/` (ADR 0002). Each analysis
folder has a README with its own run commands. See `CLAUDE.md` for working
rules.

## Conventions

- Conventional Commits (for example `feat: ...`, `fix: ...`, `chore: ...`,
  `docs: ...`).
- No em dashes in code, comments, docs, commit messages, or user-facing text.
- See `CLAUDE.md` for the full working rules and `docs/` for design notes and
  decision records.
