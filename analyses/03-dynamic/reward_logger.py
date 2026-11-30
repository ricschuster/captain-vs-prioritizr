"""Thin reward-logging wrapper around CAPTAIN's Rewards (06_dynamic_test.md).

LoggingRewards stands in for the `rewards` object of an EpisodeRunner. It
delegates everything to the wrapped `captain.Rewards` instance (so the
reward CAPTAIN computes is unchanged) and, at every `calc_reward(env)` call,
records per-step metrics:

- the step's reward terms as CAPTAIN computed them (unweighted, uncalibrated);
- species per extinction-risk class (metric 2);
- target attainment: species with at least `target_fraction` of their
  current population in protected cells (metric 3);
- protected cells and the current cost of the protected set (metric 4).

`reset()` also records a step-0 row from the env passed at construction,
since `EpisodeRunner.run_episode()` calls `env.reset()` before
`rewards.reset()` (captain/algorithms/episode.py, lines 119 and 122).
No CAPTAIN code is modified.
"""

from __future__ import annotations

from typing import Any

import torch


class LoggingRewards:
    def __init__(self, rewards, env=None, target_fraction: float = 0.1):
        # set via __dict__ so __getattr__/__setattr__ delegation stays simple
        self.__dict__["_inner"] = rewards
        self.__dict__["_env"] = env
        self.__dict__["target_fraction"] = target_fraction
        self.__dict__["steps"] = []

    # --- delegation -------------------------------------------------------
    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._inner, name, value)

    # --- logged calls -----------------------------------------------------
    def reset(self) -> None:
        self._inner.reset()
        self.__dict__["steps"] = []
        if self._env is not None:
            self._record(self._env, None)

    def calc_reward(self, env) -> None:
        self._inner.calc_reward(env)
        self._record(env, self._inner.episode_reward_history[-1])

    def calc_total_reward(self, env) -> float:
        self.calc_reward(env)
        return self._inner.get_weighted_reward()

    # --- metrics ----------------------------------------------------------
    def _record(self, env, step_terms) -> None:
        with torch.no_grad():
            classes = env.species_extinction_risk  # dict class name -> count
            frac = env.protected_population_fraction
            n_target = int((frac >= self.target_fraction).sum().item())
            prot = env.protected_cells_mask
            cost = float(torch.dot(env.costs.data.flatten(),
                                   env.protection_matrix.data.flatten()).item())
            row = {
                "step": int(env.step_num),
                "protected_cells": int(prot.sum().item()),
                "protected_cost": cost,
                "n_species_target_met": n_target,
                "total_population": float(env.h.sum().item()),
            }
            row.update({f"risk_{k}": int(v) for k, v in classes.items()})
            names = self._inner.names
            for i, n in enumerate(names):
                row[f"term_{n}"] = None if step_terms is None else float(step_terms[i])
        self.steps.append(row)

    def weighted_terms(self) -> dict[str, float]:
        """Episode totals per term with reward weights and calibration applied."""
        inner = self._inner
        w = (inner.episode_rewards * inner._reward_weights * inner._reward_calibration)
        return {n: float(x) for n, x in zip(inner.names, w.tolist())}
