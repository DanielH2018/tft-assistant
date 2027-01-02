"""Where the tool keeps what it writes, and how it writes a file there.

The match store, the static-data cache and the page come back from an API or a build. The edits
and the comp ids they are keyed by do not, so they sit apart under `keep/`, which is the one
directory an unattended run has to back up.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterable
from pathlib import Path

_KEPT_SECONDS = 24 * 3600
"""How long a file named by its content outlives the last build that named it, for the pages opened before that build."""


def state_path(name: str, default: str) -> Path:
    """`name` under `TFT_STATE_DIR` when that is set, and `default` when it is not.

    A person's machine keeps the store and the cache in their usual places under the home
    directory. An unattended run has one volume, so it names one directory for both.
    """
    root = os.environ.get("TFT_STATE_DIR")
    return Path(root) / name if root else Path(default).expanduser()


def write_whole(target: Path, content: str | bytes) -> None:
    """Write a file in one step, and its directory where there is none.

    A reader gets the old file or the new one. A run stopped half-way leaves the old one.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}.partial")
    partial.write_bytes(content.encode() if isinstance(content, str) else content)
    partial.replace(target)


def prune_unnamed(folder: Path, named: Iterable[Path]) -> None:
    """Delete the files of `folder` that no build has named for a day. `named` is the files this build names."""
    kept = set(named)
    for file in kept:
        os.utime(file)
    for unnamed in set(folder.iterdir()) - kept if folder.is_dir() else ():
        if time.time() - unnamed.stat().st_mtime > _KEPT_SECONDS:
            unnamed.unlink()
