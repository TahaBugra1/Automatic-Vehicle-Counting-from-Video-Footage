import shutil
import subprocess
from pathlib import Path

import pytest


def test_start_accepts_empty_install_hash(tmp_path):
    if not shutil.which("powershell"):
        pytest.skip("Windows PowerShell unavailable")
    hash_file = tmp_path / "empty.sha256"
    hash_file.write_bytes(b"")
    script = Path(__file__).resolve().parents[1] / "start.ps1"
    hash_line = next(
        line for line in script.read_text(encoding="utf-8").splitlines()
        if "Get-Content -Path $hashFile -Raw" in line
    )
    command = (
        "$ErrorActionPreference = 'Stop'; "
        f"$hashFile = '{hash_file}'; $storedHash = ''; "
        f"{hash_line}; Write-Output ('hash=' + $storedHash)"
    )
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True, text=True, timeout=10, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "hash=" in result.stdout
