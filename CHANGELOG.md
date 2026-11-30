# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- `analyses/03-dynamic/`: CAPTAIN training (`train.py`) and evaluation
  (`evaluate.py`) for issue #8, with the reward-logging wrapper and run
  manifests. CAPTAIN's own training example is loaded unmodified from the
  v3.0.0rc1 checkout, so no CAPTAIN code is copied into the repo.
- CI: `changes` job so docs-only PRs skip stack jobs, a single required
  `checks` job, a commented cache example, and an opt-in `warm-cache.yml`.
- Hints in `CLAUDE.md`, `CONTRIBUTING.md`, `.gitignore` and the handoff
  template.
- Initial project harness: issue and PR templates, contribution and security
  policies, docs structure (design, decisions, handoffs), and Claude Code
  working rules.

### Changed

- `ci.yml` runs on pull requests only; `bootstrap-repo-settings.sh` gates on
  `checks` by default.
