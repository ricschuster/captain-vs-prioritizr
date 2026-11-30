"""Run manifests with the ADR 0002 point 6 and ADR 0004 point 4 fields."""

from __future__ import annotations

import datetime as dt
import json
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import torch


def _nvidia(field: str) -> str | None:
    try:
        out = subprocess.run(
            ["nvidia-smi", f"--query-gpu={field}", "--format=csv,noheader"],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip().splitlines()[0]
    except Exception:
        return None


def captain_source() -> dict:
    """CAPTAIN version and the git commit it was installed from."""
    dist = metadata.distribution("captain3")
    info = {"captain_version": dist.version}
    try:
        direct = json.loads(dist.read_text("direct_url.json"))
        info["captain_url"] = direct.get("url")
        info["captain_tag"] = direct.get("vcs_info", {}).get("requested_revision")
        info["captain_commit"] = direct.get("vcs_info", {}).get("commit_id")
    except Exception:
        pass
    return info


def device_fields(device: str) -> dict:
    cuda = device.startswith("cuda") and torch.cuda.is_available()
    return {
        "device": device,
        "gpu_name": torch.cuda.get_device_name(0) if cuda else None,
        "nvidia_driver": _nvidia("driver_version") if cuda else None,
        "torch_version": torch.__version__,
        "torch_cuda": torch.version.cuda,
        "cpu": platform.processor() or platform.machine(),
    }


def write_manifest(path: Path | str, **fields) -> dict:
    m = {
        "written": dt.datetime.now().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "host": platform.node(),
        **captain_source(),
        **device_fields(fields.get("device", "cpu")),
        **fields,
    }
    Path(path).write_text(json.dumps(m, indent=2, default=str) + "\n")
    return m
