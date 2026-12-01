# 0004 CUDA torch on the workstation GPU for CAPTAIN training

## Status

Accepted (2026-11-30). Supersedes the "CPU-only torch" part of point 1 of
`0002-analysis-stack.md` for CAPTAIN training and evaluation runs; the rest
of ADR 0002 stands. The evaluation part of point 1 is superseded by
`0005-cpu-evaluation.md`: reported evaluation episodes run on CPU.

## Context

ADR 0002 chose CPU-only torch because the default Linux wheels pull several
GB of CUDA libraries and the laptop has no usable GPU. The dynamic test
(`docs/design/06_dynamic_test.md`, issue #8) needs many CAPTAIN training
runs, and the workstation (Threadripper 3960X, RTX 3090) is now set up.
Timing on the workstation, CAPTAIN's `examples/train_policy.py` (dynamic toy,
58,315 cells, 6 perturbations; `local-data/03-dynamic-timing/README.md`):

- CPU: 11 s per epoch with 6 workers, about 2x the laptop. The simulator is
  memory-bandwidth bound, so concurrent runs slow each other in proportion
  and parallel seeds save no time.
- GPU: 0.6 to 0.7 s per epoch, about 1.8 min per 150-epoch run, so about
  17x faster than CPU on the same machine. Several GPU runs at once saturate the
  card with no gain.
- Quality, mean training reward over the last 25 of 150 epochs: GPU 5 seeds
  -7.16 to -7.37, CPU 3 seeds -7.26 to -7.46. Same range.
- GPU and CPU runs with the same seed differ from epoch 0, because the
  tie-break noise is drawn from a generator on the run's device
  (`captain/agents/policy_network.py:186`, `:251`).
- GPU runs are seed-reproducible on this machine: rerunning seed 1 from a
  fresh environment matched the earlier run exactly, every epoch of 150.
  CAPTAIN's GPU path evaluates perturbations in sequence in one runner
  (`captain/algorithms/evolution_train.py:231-240`), so the worker-to-
  perturbation drift seen on CPU (`review-notes/captain_code.md`
  section 5.2) does not arise.

## Decision

1. **Reported CAPTAIN runs use the GPU.** Every CAPTAIN training and
   evaluation run reported in this project runs on the workstation's RTX
   3090 with CUDA torch. CPU runs are for development and smoke tests only
   and are never mixed with GPU runs in a reported result.
2. **One lockfile, two torch dependency groups.** `analyses/pyproject.toml`
   pins `torch==2.10.0` once, and two mutually exclusive dependency groups
   pick the build: `cpu` (PyTorch CPU index, as before, and the default
   group) and `cu128` (PyTorch CUDA 12.8 index). They are declared as a uv
   conflict, so both cannot be installed together. All other packages share
   one resolution in `analyses/uv.lock`.
   - Laptop and analysis venv: `uv sync --frozen` into
     `local-data/venv-analyses`, unchanged.
   - Workstation GPU venv: `uv sync --frozen --no-default-groups --group
     cu128` into `local-data/venv-gpu`. Run scripts there with the venv's
     `python` or `uv run --no-sync`.
3. **Run GPU jobs one at a time** on the card.
4. **Manifests record the device:** device type, GPU name, NVIDIA driver,
   `torch.__version__` and `torch.version.cuda`, alongside ADR 0002 point 6.
5. **A small CPU check is reported beside the GPU results:** 3 seeds
   trained on CPU with the final settings and scored on the same evaluation
   episodes. Like HiGHS in ADR 0003, it gives a route that does not need
   the special hardware.

A second lockfile for the GPU environment was rejected: it would duplicate
every other pin and let the two environments drift apart. Optional extras
were tried and rejected: no extra can be the default, so a plain `uv sync`
or `uv run` would replace the CPU build with PyPI's CUDA build.

## Consequences

- About 17x faster training makes more seeds and longer training cheap,
  which strengthens the CAPTAIN side of the comparison
  (`06_dynamic_test.md`).
- GPU runs can be reproduced exactly from their seed on the same hardware
  and software, which the CPU multi-worker path cannot.
- The CPU path is unchanged: plain `uv sync --frozen` installs exactly the
  packages of the previous lockfile, and existing commands still work. The
  lockfile grows by the CUDA torch wheel and about 20 NVIDIA runtime
  packages, downloaded only with `cu128`.
- In the GPU venv, a plain `uv run` or `uv sync` would switch back to the
  CPU build. `--group cu128` without `--no-default-groups` fails with a
  conflict error rather than installing the wrong build.
- Rerunning reported CAPTAIN results exactly needs an NVIDIA GPU with a
  driver that supports CUDA 12.8. On a CPU, results should be similar in
  quality but will not match seed for seed; the CPU check (point 5) shows
  how close.
- The GPU and CPU comparison so far covers training reward only; the CPU
  check adds evaluation episodes. It costs about 1.5 h of CPU time at
  150 epochs (11 s per epoch), about 6 h at 600.
