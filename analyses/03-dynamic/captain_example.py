"""Load CAPTAIN's own toy-problem setup from its unmodified example script.

CAPTAIN v3 is licensed CC-BY-NC-ND-4.0, so this repo does not carry a copy
or an edited version of its code. Instead, `load()` reads
`examples/train_policy.py` from a CAPTAIN v3.0.0rc1 source checkout,
checks its SHA-256 against the tagged file, runs it as a module (its
`main()` is not called) and then sets the few module-level settings that
`create_episode_runner()` reads: data folder, calibration file, seed and
device. Everything else (simulator, features, policy network, rewards,
budget) is CAPTAIN's example as shipped.

The example creates a results folder next to its own path at import
(`examples/train_policy.py`, line 114). `load()` points the module's
`__file__` into a temporary folder so nothing is written into the CAPTAIN
checkout or the data folder.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import types
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

EXAMPLE_PATH = "examples/train_policy.py"
# sha256 of examples/train_policy.py at tag v3.0.0rc1 (commit 5a9183f)
EXAMPLE_SHA256 = "b818551d26eccda712ef7aa50b4ef75d29f6981d838dee8083450ae53ea06ca4"

# Training settings hard-coded in the example's main()
# (examples/train_policy.py, lines 383 to 389); our train.py uses the same.
INITIAL_ALPHA = 0.05
INITIAL_SIGMA = 0.3
EPSILON_REWARD = 0.75


def example_file(captain_src: Path | str) -> Path:
    path = Path(captain_src) / EXAMPLE_PATH
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXAMPLE_SHA256:
        raise RuntimeError(
            f"{path} does not match CAPTAIN v3.0.0rc1 (sha256 {digest}); "
            "use an unmodified checkout of the v3.0.0rc1 tag"
        )
    return path


def load(captain_src: Path | str, data_dir: Path | str, seed: int = 1,
         device: str | None = None) -> types.ModuleType:
    """Return CAPTAIN's train_policy example as a module, set up for our runs.

    Call `mod.create_episode_runner()` for a fresh EpisodeRunner on the toy
    dynamic problem.
    """
    path = example_file(captain_src)
    mod = types.ModuleType("captain_train_policy_example")
    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / "examples" / "train_policy.py"
        fake.parent.mkdir()
        mod.__file__ = str(fake)
        exec(compile(path.read_text(), str(path), "exec"), mod.__dict__)

    data_dir = Path(data_dir)
    mod.DATA_DIR = data_dir
    mod.CALIBRATION_FILE = data_dir / "reward_calibration.json"
    mod.SEED = int(seed)
    if device is not None:
        mod.DEVICE = device
    mod.PLOT_FEATURES = False
    mod.PLOT_DATA = False
    mod.EXAMPLE_FILE = str(path)
    return mod


def settings(mod: types.ModuleType) -> dict:
    """Problem settings for run manifests."""
    return {
        "captain_example": EXAMPLE_PATH,
        "captain_example_sha256": EXAMPLE_SHA256,
        "data_dir": str(mod.DATA_DIR),
        "calibration_file": str(mod.CALIBRATION_FILE),
        "reward_weights": mod.REWARD_WEIGHTS.tolist(),
        "threat_weights": [1, 0, -8, -16, -32],
        "n_time_steps": mod.N_TIME_STEPS,
        "target_protected_fraction": mod.TARGET_PROTECTED_CELLS_FRACTION,
        "cells_per_step": mod.CELLS_PER_STEP,
        "n_perturbations": mod.N_PERTURBATIONS,
        "advantage_normalization": mod.ADVANTAGE_NORMALIZATION,
    }
