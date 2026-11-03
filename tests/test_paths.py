import os
import sys
import time
from pathlib import Path

import pytest

from visionflow import paths
from visionflow.paths import data_dir, output_dir, resolve_within, sweep_uploads, upload_dir

REPO_ROOT = Path(__file__).resolve().parents[1]


def _clear_env(monkeypatch):
    for name in ("VISIONFLOW_DATA_DIR", "LOCALAPPDATA", "XDG_DATA_HOME"):
        monkeypatch.delenv(name, raising=False)


def test_env_override_wins_everywhere(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", str(tmp_path / "custom"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    for platform in ("win32", "linux"):
        monkeypatch.setattr(paths.sys, "platform", platform)
        assert data_dir() == tmp_path / "custom"
    assert upload_dir() == tmp_path / "custom" / "uploads"
    assert output_dir() == tmp_path / "custom" / "outputs"


def test_windows_uses_localappdata(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setattr(paths.sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData" / "Local"))
    assert data_dir() == tmp_path / "AppData" / "Local" / "visionflow"


def test_windows_without_localappdata_falls_back_to_home(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setattr(paths.sys, "platform", "win32")
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    assert data_dir() == tmp_path / "AppData" / "Local" / "visionflow"


def test_other_platforms_use_xdg_data_home(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setattr(paths.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert data_dir() == tmp_path / "xdg" / "visionflow"


def test_other_platforms_default_to_local_share(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setattr(paths.sys, "platform", "darwin")
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    assert data_dir() == tmp_path / ".local" / "share" / "visionflow"


def test_empty_env_values_are_ignored(tmp_path, monkeypatch):
    _clear_env(monkeypatch)
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", "  ")
    monkeypatch.setattr(paths.sys, "platform", "linux")
    monkeypatch.setenv("XDG_DATA_HOME", "")
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    assert data_dir() == tmp_path / ".local" / "share" / "visionflow"


def test_data_override_is_absolute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", "relative-data")
    assert data_dir() == (tmp_path / "relative-data").resolve()
    monkeypatch.setenv("VISIONFLOW_DATA_DIR", "~/visionflow-test")
    assert data_dir() == (Path.home() / "visionflow-test").resolve()


def test_symlink_escape_rejected(tmp_path):
    root = tmp_path / "uploads"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlink creation unavailable")
    with pytest.raises(ValueError):
        resolve_within(root, link / "source.avi")


def test_real_default_is_outside_the_repository(monkeypatch):
    monkeypatch.delenv("VISIONFLOW_DATA_DIR", raising=False)
    resolved = data_dir().resolve()
    assert REPO_ROOT.resolve() not in (resolved, *resolved.parents)


def _age(path: Path, seconds: float) -> None:
    old = time.time() - seconds
    os.utime(path, (old, old))


def test_sweep_uploads_removes_old_and_empty_folders_only(tmp_path):
    root = tmp_path / "uploads"
    old, fresh, empty, other = "a" * 32, "b" * 32, "c" * 32, "not-an-id"
    for name in (old, fresh, empty, other):
        (root / name).mkdir(parents=True)
    for name in (old, fresh, other):
        (root / name / "v.mp4").write_bytes(b"x")
    _age(root / old / "v.mp4", 25 * 3600)
    _age(root / old, 25 * 3600)
    _age(root / other, 25 * 3600)
    removed = sweep_uploads(root)
    assert sorted(removed) == sorted([old, empty])
    assert sorted(p.name for p in root.iterdir()) == sorted([fresh, other])


def test_sweep_uploads_keeps_folder_with_a_recent_file(tmp_path):
    root = tmp_path / "uploads"
    folder = root / ("d" * 32)
    folder.mkdir(parents=True)
    (folder / "v.mp4").write_bytes(b"x")
    _age(folder, 25 * 3600)  # folder mtime is old but the file is new
    assert sweep_uploads(root) == []
    assert folder.is_dir()


def test_sweep_uploads_on_missing_root_is_a_no_op(tmp_path):
    assert sweep_uploads(tmp_path / "missing") == []


# --- single-instance lock -------------------------------------------------------------------


def test_instance_lock_is_exclusive_and_released(tmp_path):
    """Real OS lock of this platform (a second handle in the same process conflicts too)."""
    first = paths.acquire_instance_lock(tmp_path / "data")
    assert first.path == tmp_path / "data" / ".lock"
    with pytest.raises(paths.InstanceLockError, match="already running"):
        paths.acquire_instance_lock(tmp_path / "data")
    first.release()
    first.release()  # idempotent
    second = paths.acquire_instance_lock(tmp_path / "data")
    second.release()


class FakeLocker:
    """Stands in for msvcrt / fcntl: one holder per file, records calls."""

    LK_NBLCK, LK_UNLCK = 2, 0
    LOCK_EX, LOCK_NB, LOCK_UN = 2, 4, 8

    def __init__(self):
        self.held: set[str] = set()
        self.calls: list[tuple] = []
        self.names: dict[int, str] = {}

    def _take(self, fd, op):
        name = self.names[fd]
        self.calls.append((op, name))
        if op == "lock":
            if name in self.held:
                raise OSError("locked")
            self.held.add(name)
        else:
            self.held.discard(name)

    def locking(self, fd, mode, nbytes):  # msvcrt
        assert nbytes == 1
        self._take(fd, "lock" if mode == self.LK_NBLCK else "unlock")

    def flock(self, fd, op):  # fcntl
        if op == self.LOCK_EX | self.LOCK_NB:
            self._take(fd, "lock")
        else:
            assert op == self.LOCK_UN
            self._take(fd, "unlock")


@pytest.mark.parametrize(("platform", "module"), [("win32", "msvcrt"), ("linux", "fcntl")])
def test_lock_branches_per_platform(tmp_path, monkeypatch, platform, module):
    fake = FakeLocker()
    real_open = open

    def tracking_open(path, mode):
        handle = real_open(path, mode)
        fake.names[handle.fileno()] = str(path)
        return handle

    monkeypatch.setattr(paths.sys, "platform", platform)
    monkeypatch.setitem(sys.modules, module, fake)
    monkeypatch.setattr(paths, "open", tracking_open, raising=False)
    lock = paths.acquire_instance_lock(tmp_path)
    with pytest.raises(paths.InstanceLockError, match=str(tmp_path).replace("\\", "\\\\")):
        paths.acquire_instance_lock(tmp_path)
    lock.release()
    again = paths.acquire_instance_lock(tmp_path)
    again.release()
    name = str(tmp_path / ".lock")
    assert fake.calls == [("lock", name), ("lock", name), ("unlock", name), ("lock", name),
                          ("unlock", name)]  # fmt: skip
