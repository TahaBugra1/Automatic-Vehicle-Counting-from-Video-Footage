"""Where visionflow keeps its data (uploads and results) and how stale uploads are cleaned up.

The data folder is deliberately outside the repository, so uploaded videos and results are not
picked up by a synced folder (OneDrive, Dropbox, ...) the repository may live in:

1. `VISIONFLOW_DATA_DIR` if set (and not blank);
2. on Windows `%LOCALAPPDATA%\\visionflow` (local, not roamed or synced by default);
3. elsewhere `$XDG_DATA_HOME/visionflow`, or `~/.local/share/visionflow`.

`uploads/` and `outputs/` are subfolders of it.
"""

import os
import re
import shutil
import sys
import time
from pathlib import Path

APP_NAME = "visionflow"
ENV_DATA_DIR = "VISIONFLOW_DATA_DIR"
UPLOAD_MAX_AGE_S = 24 * 3600

_HEX_ID = re.compile(r"[0-9a-f]{32}")


def _env(name: str) -> str | None:
    value = os.environ.get(name, "").strip()
    return value or None


def data_dir() -> Path:
    override = _env(ENV_DATA_DIR)
    if override is not None:
        return Path(override).expanduser().resolve()
    if sys.platform == "win32":
        local = _env("LOCALAPPDATA")
        base = Path(local) if local is not None else Path.home() / "AppData" / "Local"
        return base / APP_NAME
    xdg = _env("XDG_DATA_HOME")
    base = Path(xdg) if xdg is not None else Path.home() / ".local" / "share"
    return base / APP_NAME


def upload_dir() -> Path:
    return data_dir() / "uploads"


def output_dir() -> Path:
    return data_dir() / "outputs"


def validation_dir() -> Path:
    """Root for local human-validation projects, outside the repository."""
    return data_dir() / "validation"


def resolve_within(root: Path, candidate: Path) -> Path:
    """Resolve a source path and require it to stay strictly below root."""
    root = Path(root).resolve()
    candidate = Path(candidate).resolve()
    if candidate == root or root not in candidate.parents:
        raise ValueError(f"path outside allowed root: {candidate}")
    return candidate


def _newest_mtime(folder: Path) -> float:
    newest = folder.stat().st_mtime
    for path in folder.rglob("*"):
        try:
            newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    return newest


def sweep_uploads(root: Path, max_age_s: float = UPLOAD_MAX_AGE_S) -> list[str]:
    """Delete `root/<video_id>/` folders that are empty or older than `max_age_s`.

    Age is the newest mtime of the folder and its files. Only folders named like a video id
    are touched. Best effort: a folder that cannot be removed (e.g. locked) is skipped.
    Returns the ids of the removed folders.
    """
    root = Path(root)
    if not root.is_dir():
        return []
    cutoff = time.time() - max_age_s
    removed: list[str] = []
    for folder in root.iterdir():
        if not (folder.is_dir() and _HEX_ID.fullmatch(folder.name)):
            continue
        try:
            empty = not any(folder.iterdir())
            if empty or _newest_mtime(folder) < cutoff:
                shutil.rmtree(folder)
                removed.append(folder.name)
        except OSError:
            continue
    return removed


LOCK_FILE = ".lock"


class InstanceLockError(RuntimeError):
    """Another process already uses this data folder."""


def _lock_handle(handle) -> None:
    """Non-blocking exclusive lock on an open file; raises OSError if it is held."""
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_handle(handle) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class InstanceLock:
    """Held for the process lifetime (the OS also releases it when the process ends)."""

    def __init__(self, path: Path, handle):
        self.path = path
        self._handle = handle

    def release(self) -> None:
        handle, self._handle = self._handle, None
        if handle is None:
            return
        try:
            _unlock_handle(handle)
        except OSError:
            pass
        finally:
            handle.close()


def acquire_instance_lock(folder: Path) -> InstanceLock:
    """Lock `<folder>/.lock` so only one VisionFlow server uses a data folder at a time.

    Raises InstanceLockError (with the folder in the message) if another instance holds it.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / LOCK_FILE
    handle = open(path, "a+b")  # noqa: SIM115 - kept open while the lock is held
    try:
        _lock_handle(handle)
    except OSError:
        handle.close()
        raise InstanceLockError(
            f"Another VisionFlow instance is already running with the data folder {folder} "
            f"(lock file {path}). Stop it first, or set {ENV_DATA_DIR} to use another folder."
        ) from None
    return InstanceLock(path, handle)


def remove_empty_upload_folder(path: Path) -> None:
    """After a source video was deleted: drop its `<video_id>/` folder if it is now empty."""
    folder = Path(path).parent
    if not _HEX_ID.fullmatch(folder.name):
        return
    try:
        folder.rmdir()  # only succeeds for an empty folder
    except OSError:
        pass
