"""Comparison policies for the dynamic test (06_dynamic_test.md, "Policies").

Every policy has CAPTAIN's `get_actions(obs, constraint_mask, n_cells)`
signature, which is all `EpisodeRunner.run_episode()` calls
(captain/algorithms/episode.py, lines 145 to 149), so it replaces
`runner.policy` with no change to CAPTAIN. Each policy holds a reference
to the env and reads the true simulated state from it; `obs` is ignored.
Indices are into CAPTAIN's flat vector of valid cells, as
`env.update_protection_matrix()` expects.

Policies:

- `rh_rep`, `rh_loss`, `rh_loss_now`: rolling-horizon prioritizr. At each
  decision they write the step problem as GeoTIFF, run `solve_step.R`
  (Gurobi, gap 0) and return the new cells of the plan.
- `oneshot`: `rh_rep` solved once at the first decision for the whole
  budget, then released `n_cells` per step in rank order.
- Cost-aware variants (06_dynamic_test.md, "Amendment: cost-aware
  prioritizr policies"): `rh_rep_hc` and `oneshot_hc` price each cell at
  its mean cost over the rest of the horizon instead of its current cost;
  `rh_loss_hc` (end-of-horizon layers, horizon cost) and `rh_loss_now_c`
  (current layers, current cost) add a cost penalty to `rh_loss`.
- `greedy`, `random`, `none`: baselines.

Penalty sweep (06_dynamic_test.md, "Cost-penalty sweep"): a name with the
suffix `@m<value>`, such as `rh_loss_hc@m4`, multiplies that policy's
default cost penalty by the value; `@m1` writes exactly the default.

Risk-class weights are 2 ** class (1, 2, 4, 8, 16 for LC to CR), from
`env.current_ext_risk` at the decision (class 0 is LC,
captain/data/extinction_risk.py and the example's `conservation_status - 1`).
"""

from __future__ import annotations

import copy
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import rasterio
import torch

SOLVER_SCRIPT = Path(__file__).resolve().parent / "solve_step.R"
TARGET_FRACTION = 0.1


# --- state helpers -----------------------------------------------------------

def _np(x: torch.Tensor) -> np.ndarray:
    return x.detach().cpu().numpy().astype(np.float64)


def risk_weights(env) -> np.ndarray:
    """Feature weight per species from its current risk class: 2 ** class."""
    return 2.0 ** _np(env.current_ext_risk)


def current_cost(env) -> np.ndarray:
    """Current cost per cell (mean over cost layers; the toy data have one)."""
    return _np(env.costs.data).mean(0)


def horizon_mean_cost(env, n_steps: int) -> np.ndarray:
    """Mean cost per cell over the steps a cell protected now would pay for.

    CAPTAIN's `CalcRewardPersistentCost` charges the current cost of the
    protected set at every step, after `env.step()` has updated the cost
    layer (captain/agents/rewards.py, lines 101 to 105;
    captain/algorithms/episode.py, lines 177 to 180). A cell protected at
    decision step t therefore pays the costs after updates t + 1 to
    n_steps. This advances a copy of the cost layer with its own
    `update()` and averages those costs (mean over cost layers too).
    """
    future = copy.deepcopy(env.costs)
    total, n = 0.0, n_steps - int(env.step_num)
    for _ in range(n):
        future.update()
        total = total + _np(future.data).mean(0)
    return total / n


def layer_at_end(layer, env, n_steps: int):
    """A copy of a dynamic SpatialData layer advanced to the end of the horizon.

    `BioEnv.step()` calls `layer.update()` once per time step
    (captain/environment/bioenv.py, lines 345 to 358), so after the last
    step the layer has had `n_steps` updates; at decision step t it has had
    t. The copy gets the remaining `n_steps - t` updates through the layer's
    own `update()`, so any drift or multiplier is applied as CAPTAIN would.
    """
    future = copy.deepcopy(layer)
    for _ in range(n_steps - int(env.step_num)):
        future.update()
    return future


def saved_capacity(env, sdms, disturbance) -> np.ndarray:
    """Carrying capacity that protecting each cell saves, per species (S, N).

    Protection removes a cell's disturbance (edge_factor is 0 in the toy
    example), so it raises species s's carrying capacity in cell x by
    k_s * SDM_thr[s, x] * (sensitivity @ disturbance)[s, x] / n_layers
    (captain/environment/bioenv.py, lines 396 to 422).
    """
    if float(env.edge_factor) != 0.0:
        raise NotImplementedError("saved_capacity assumes edge_factor = 0")
    impact = env.sensitivity_rates @ disturbance.data / disturbance.shape[0]
    saved = env.species_k.unsqueeze(1) * sdms.data_min_threshold * impact
    return _np(saved)


# --- R step solver -----------------------------------------------------------

class StepSolver:
    """Writes one decision's problem as GeoTIFF + JSON and solves it in R."""

    def __init__(self, env, template: Path | str, workdir: Path | str,
                 time_limit: float = 600.0, threads: int | None = None,
                 keep_inputs: bool = False):
        self.rows, self.cols = (np.asarray(c) for c in env.sdms.coords)
        with rasterio.open(template) as src:
            prof = src.profile
        prof.update(dtype="float32", nodata=np.nan, compress="lzw", tiled=False)
        for k in ("blockxsize", "blockysize"):
            prof.pop(k, None)
        self.profile = prof
        self.workdir = Path(workdir)
        self.time_limit = float(time_limit)
        self.threads = threads
        self.keep_inputs = keep_inputs

    def _write(self, path: Path, bands: list[np.ndarray]) -> None:
        H, W = self.profile["height"], self.profile["width"]
        with rasterio.open(path, "w", **dict(self.profile, count=len(bands))) as dst:
            for i, b in enumerate(bands, start=1):
                g = np.full((H, W), np.nan, dtype=np.float32)
                g[self.rows, self.cols] = b
                dst.write(g, i)

    def solve(self, tag: str, spec: dict, features: np.ndarray,
              cost: np.ndarray | None, locked: np.ndarray) -> tuple[np.ndarray, dict]:
        """Solve one step; return the plan (0/1 per valid cell) and the solve log."""
        d = self.workdir / tag
        d.mkdir(parents=True, exist_ok=True)
        n = features.shape[1]
        self._write(d / "pu.tif", [np.ones(n)])
        self._write(d / "features.tif", list(features))
        self._write(d / "locked.tif", [locked.astype(np.float64)])
        if cost is not None:
            self._write(d / "cost.tif", [cost])
        spec = dict(spec, gap=0, time_limit=self.time_limit, threads=self.threads)
        (d / "step.json").write_text(json.dumps(spec, indent=2) + "\n")

        t0 = time.time()
        res = subprocess.run(["Rscript", str(SOLVER_SCRIPT), str(d)],
                             capture_output=True, text=True)
        wall = time.time() - t0
        (d / "solve.out").write_text(res.stdout + res.stderr)
        if res.returncode != 0:
            raise RuntimeError(f"solve_step.R failed for {d}:\n{res.stderr[-3000:]}")

        with rasterio.open(d / "plan.tif") as src:
            plan = src.read(1)[self.rows, self.cols]
        log = json.loads((d / "solve.json").read_text())
        log["wall_s"] = round(wall, 3)
        if not self.keep_inputs:
            for f in ("pu.tif", "features.tif", "locked.tif", "cost.tif"):
                (d / f).unlink(missing_ok=True)
        return np.nan_to_num(plan, nan=0.0) > 0.5, log


# --- policies ----------------------------------------------------------------

class _Policy:
    name = "policy"

    def __init__(self, env):
        self.env = env
        self.log: list[dict] = []
        self.episode = 0

    def reset(self, seed: int | None = None) -> None:
        """Start a new episode (called before `run_episode()`)."""
        self.log = []
        self.episode = seed if seed is not None else self.episode + 1

    def _indices(self, idx: np.ndarray) -> torch.Tensor:
        return torch.as_tensor(np.asarray(idx, dtype=np.int64), device=self.env.device)

    def _available(self, constraint_mask) -> np.ndarray:
        return ~constraint_mask.detach().cpu().numpy().astype(bool)

    def get_actions(self, observation, constraint_mask=None, **kwargs) -> torch.Tensor:
        raise NotImplementedError


class NoProtection(_Policy):
    name = "none"

    def get_actions(self, observation, constraint_mask=None, **kwargs):
        return self._indices([])


class RandomPolicy(_Policy):
    """`n_cells` random unprotected cells, seeded per episode."""
    name = "random"

    def reset(self, seed=None):
        super().reset(seed)
        self.rng = np.random.default_rng(self.episode)

    def get_actions(self, observation, constraint_mask=None, **kwargs):
        free = np.flatnonzero(self._available(constraint_mask))
        return self._indices(self.rng.choice(free, kwargs["n_cells"], replace=False))


class GreedyPolicy(_Policy):
    """Top `n_cells` by risk-weighted population share per unit cost.

    score[x] = sum_s w_s h[s, x] / P_s / cost[x], with P_s the species'
    current total. About 62% of toy cells cost 0; their score is computed
    with cost 1e-12, so they rank first, ordered by population share.
    """
    name = "greedy"

    def get_actions(self, observation, constraint_mask=None, **kwargs):
        env = self.env
        h = _np(env.h)
        share = (risk_weights(env)[:, None] * h / h.sum(1, keepdims=True)).sum(0)
        score = share / np.maximum(current_cost(env), 1e-12)
        score[~self._available(constraint_mask)] = -np.inf
        k = kwargs["n_cells"]
        top = np.argpartition(-score, k - 1)[:k]
        return self._indices(top)


class _PrioritizrPolicy(_Policy):
    def __init__(self, env, solver: StepSolver, n_steps: int,
                 horizon_cost: bool = False):
        super().__init__(env)
        self.solver = solver
        self.n_steps = n_steps
        self.horizon_cost = horizon_cost
        self.penalty_mult = 1.0

    def _cost(self) -> np.ndarray:
        if self.horizon_cost:
            return horizon_mean_cost(self.env, self.n_steps)
        return current_cost(self.env)

    def _tag(self) -> str:
        return f"{self.name}/ep{self.episode}/t{int(self.env.step_num):02d}"

    def _rep_problem(self, n_total: int):
        """`rh_rep`: min shortfall on current populations, cost penalty, |P| locked in.

        Same mapping as step 1 (analyses/01-static-toy/solve_prioritizr.R):
        relative targets 0.1 of each species' current total, feature
        weights w, planning-unit cost 1 with budget n_total, a linear
        penalty sum(w) / C on the cost, and sum x = n_total. The cost is
        the current cost, or with `horizon_cost` the mean cost over the
        rest of the horizon (C is then the sum of that mean over cells).
        """
        env = self.env
        h = _np(env.h)
        w = risk_weights(env)
        keep = h.sum(1) > 0
        cost = self._cost()
        spec = {"mode": "rep", "n_select": int(n_total),
                "cost": "horizon_mean" if self.horizon_cost else "current",
                "target": TARGET_FRACTION, "weights": w[keep].tolist(),
                "penalty": float(w[keep].sum() / cost.sum()) * self.penalty_mult,
                "penalty_mult": self.penalty_mult,
                "species_dropped": int((~keep).sum())}
        locked = _np(env.protected_cells_mask.float()) > 0
        return spec, h[keep], cost, locked


class RollingHorizonRep(_PrioritizrPolicy):
    def __init__(self, env, solver, n_steps, horizon_cost=False):
        super().__init__(env, solver, n_steps, horizon_cost)
        self.name = "rh_rep_hc" if horizon_cost else "rh_rep"

    def get_actions(self, observation, constraint_mask=None, **kwargs):
        n_new = kwargs["n_cells"]
        n_prot = int(self.env.protected_cells_mask.sum().item())
        spec, feats, cost, locked = self._rep_problem(n_prot + n_new)
        plan, log = self.solver.solve(self._tag(), spec, feats, cost, locked)
        new = np.flatnonzero(plan & ~locked)
        self._check(new, n_new, log)
        return self._indices(new)

    def _check(self, new, n_new, log):
        log.update(step=int(self.env.step_num), n_new=int(len(new)))
        self.log.append(log)
        if len(new) != n_new:
            raise RuntimeError(f"{self.name}: plan adds {len(new)} cells, expected {n_new}")


class RollingHorizonLoss(RollingHorizonRep):
    """`rh_loss` / `rh_loss_now`: max risk-weighted carrying capacity saved.

    Features are `saved_capacity()` from end-of-horizon layers (`rh_loss`)
    or current layers (`rh_loss_now`); max utility with budget n_new,
    sum x = n_new, protected cells locked out.

    With `cost`, a linear penalty U / C on the cost is added, where U is
    the total weighted utility over all cells and C the total cost: the
    objective is then utility share minus cost share, the same balance as
    step 1's mapping. The cost is the horizon mean with end-of-horizon
    layers (`rh_loss_hc`) and the current cost with current layers
    (`rh_loss_now_c`), so each variant uses one consistent view of time.
    """

    def __init__(self, env, solver: StepSolver, n_steps: int, future: bool = True,
                 cost: bool = False):
        _PrioritizrPolicy.__init__(self, env, solver, n_steps, horizon_cost=future)
        self.future = future
        self.use_cost = cost
        self.name = {(True, False): "rh_loss", (False, False): "rh_loss_now",
                     (True, True): "rh_loss_hc", (False, True): "rh_loss_now_c"}[(future, cost)]

    def get_actions(self, observation, constraint_mask=None, **kwargs):
        env = self.env
        n_new = kwargs["n_cells"]
        if self.future:
            sdms = layer_at_end(env.sdms, env, self.n_steps)
            dist = layer_at_end(env.disturbance, env, self.n_steps)
        else:
            sdms, dist = env.sdms, env.disturbance
        saved = saved_capacity(env, sdms, dist)
        w = risk_weights(env)
        keep = saved.sum(1) > 0
        spec = {"mode": "loss", "n_select": int(n_new), "weights": w[keep].tolist(),
                "layers": "end" if self.future else "current",
                "species_dropped": int((~keep).sum())}
        cost = None
        if self.use_cost:
            cost = self._cost()
            utility = float((w[keep, None] * saved[keep]).sum())
            spec.update(cost="horizon_mean" if self.future else "current",
                        penalty=utility / float(cost.sum()) * self.penalty_mult,
                        penalty_mult=self.penalty_mult)
        locked = ~self._available(constraint_mask)
        plan, log = self.solver.solve(self._tag(), spec, saved[keep], cost, locked)
        new = np.flatnonzero(plan & ~locked)
        self._check(new, n_new, log)
        return self._indices(new)


class OneShot(RollingHorizonRep):
    """`rh_rep` solved once at the first decision for `total` cells.

    The plan is then released `n_cells` per step in rank order: descending
    linear score sum_s w_s h0[s, x] / (0.1 P0_s) - penalty * cost0[x], the
    cell's own contribution to the step-0 objective before targets cap it.
    `oneshot_hc` uses the horizon-mean cost from step 0 in both.
    """

    def __init__(self, env, solver: StepSolver, n_steps: int, total: int,
                 horizon_cost: bool = False):
        super().__init__(env, solver, n_steps, horizon_cost)
        self.name = "oneshot_hc" if horizon_cost else "oneshot"
        self.total = int(total)

    def reset(self, seed=None):
        super().reset(seed)
        self.queue = None

    def get_actions(self, observation, constraint_mask=None, **kwargs):
        n_new = kwargs["n_cells"]
        if self.queue is None:
            spec, feats, cost, locked = self._rep_problem(self.total)
            plan, log = self.solver.solve(self._tag(), spec, feats, cost, locked)
            cells = np.flatnonzero(plan & ~locked)
            self._check(cells, self.total - int(locked.sum()), log)
            w = np.asarray(spec["weights"])
            tgt = TARGET_FRACTION * feats.sum(1)
            score = (w[:, None] * feats[:, cells] / tgt[:, None]).sum(0)
            score -= spec["penalty"] * cost[cells]
            self.queue = list(cells[np.argsort(-score, kind="stable")])
        free = self._available(constraint_mask)
        take = [c for c in self.queue if free[c]][:n_new]
        taken = set(take)
        self.queue = [c for c in self.queue if c not in taken]
        return self._indices(take)


def make(name: str, env, solver: StepSolver | None, n_steps: int, total: int) -> _Policy:
    """Build a comparison policy by name, with an optional `@m<value>` suffix."""
    if "@m" in name:
        base, mult = name.split("@m", 1)
        if base not in PENALISED:
            raise ValueError(f"{name!r}: @m only applies to {', '.join(PENALISED)}")
        m = float(mult)
        if not (m >= 0 and np.isfinite(m)):
            raise ValueError(f"{name!r}: penalty multiplier must be finite and >= 0")
        pol = make(base, env, solver, n_steps, total)
        pol.penalty_mult = m
        pol.name = name
        return pol
    simple = {"none": NoProtection, "random": RandomPolicy, "greedy": GreedyPolicy}
    if name in simple:
        return simple[name](env)
    if solver is None:
        raise ValueError(f"{name} needs a StepSolver")
    if name in ("rh_rep", "rh_rep_hc"):
        return RollingHorizonRep(env, solver, n_steps, horizon_cost=name.endswith("_hc"))
    if name in ("oneshot", "oneshot_hc"):
        return OneShot(env, solver, n_steps, total, horizon_cost=name.endswith("_hc"))
    loss = {"rh_loss": (True, False), "rh_loss_now": (False, False),
            "rh_loss_hc": (True, True), "rh_loss_now_c": (False, True)}
    if name in loss:
        future, cost = loss[name]
        return RollingHorizonLoss(env, solver, n_steps, future=future, cost=cost)
    raise ValueError(f"unknown policy {name!r}")


PENALISED = ("rh_rep_hc", "rh_loss_hc", "rh_loss_now_c", "oneshot_hc",
             "rh_rep", "oneshot")
NAMES = ("rh_rep_hc", "rh_loss_hc", "rh_loss_now_c", "oneshot_hc",
         "rh_rep", "rh_loss", "rh_loss_now", "oneshot", "greedy", "random", "none")
