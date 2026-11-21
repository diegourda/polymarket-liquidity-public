"""Code, parameter and dependency provenance; unavailable values stay unknown."""

import hashlib
import subprocess
from pathlib import Path

from .collect import now
from .roster import digest


def provenance(config):
    root = Path(__file__).resolve().parent.parent
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    lock = root / "requirements.txt"
    lock_hash = hashlib.sha256(lock.read_bytes()).hexdigest() if lock.exists() else None
    return dict(
        created_at_utc=now(),
        git_commit=commit,
        git_commit_unknown=commit is None,
        config=config,
        config_hash=digest(config),
        dependency_lock_path="requirements.txt",
        dependency_lock_hash=lock_hash,
        dependency_lock_hash_unknown=lock_hash is None,
    )
