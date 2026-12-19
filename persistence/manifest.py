"""``manifest.json``: what produced one scenario's baseline results."""
import hashlib
import json
import platform
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from typing import Any, Dict

REPO_ROOT = Path(__file__).resolve().parents[1]
INPUT_PATTERNS = ("data/*.json", "data/*.csv", "data/regions/*.json")
RECORDED_PACKAGES = ("numpy", "scipy", "simpy")


def _git(*args: str) -> str | None:
    try:
        result = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def input_hashes() -> Dict[str, str]:
    paths = sorted(path for pattern in INPUT_PATTERNS for path in REPO_ROOT.glob(pattern))
    return {
        path.relative_to(REPO_ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }


def collect_provenance() -> Dict[str, Any]:
    """Code, inputs and versions. Call it before the runs, since files can change during a batch."""
    changes = _git("status", "--porcelain", "--untracked-files=no")
    return {
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _git("rev-parse", "HEAD"),
        "uncommitted_changes": None if changes is None else bool(changes),
        "input_sha256": input_hashes(),
        "python": platform.python_version(),
        "packages": {package: version(package) for package in RECORDED_PACKAGES},
    }


def write_manifest(path: Path, provenance: Dict[str, Any], scenario_config, settings: Dict[str, Any]) -> None:
    manifest = {
        **provenance,
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "settings": settings,
        "scenario_config": asdict(scenario_config),
    }
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
