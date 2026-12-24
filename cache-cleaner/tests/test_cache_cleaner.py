from datetime import datetime, timedelta
import os
from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import cleaner_cache


def test_clean_directory_removes_old_files(tmp_path: Path) -> None:
    old_file = tmp_path / "old.tmp"
    new_file = tmp_path / "new.tmp"
    old_file.write_bytes(b"x" * 100)
    new_file.write_bytes(b"y" * 50)

    old_ts = (datetime.now() - timedelta(days=10)).timestamp()
    os.utime(old_file, (old_ts, old_ts))

    count, freed = cleaner_cache._clean_directory(tmp_path, max_age_days=7, dry_run=False)
    assert count == 1
    assert freed == 100
    assert not old_file.exists()
    assert new_file.exists()


def test_clean_directory_dry_run_keeps_files(tmp_path: Path) -> None:
    old_file = tmp_path / "old.tmp"
    old_file.write_bytes(b"x" * 200)
    old_ts = (datetime.now() - timedelta(days=10)).timestamp()
    os.utime(old_file, (old_ts, old_ts))

    count, freed = cleaner_cache._clean_directory(tmp_path, max_age_days=7, dry_run=True)
    assert count == 1
    assert freed == 200
    assert old_file.exists()


def test_scan_cache_sizes_returns_dict(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    (cache_dir / "data.bin").write_bytes(b"x" * 1024)

    monkeypatch.setattr(cleaner_cache, "WINDOWS_TEMP", cache_dir)
    monkeypatch.setattr(cleaner_cache, "BROWSER_CACHES", {})
    monkeypatch.setattr(cleaner_cache, "THUMBNAILS", tmp_path / "nonexistent")

    sizes = cleaner_cache.scan_cache_sizes()
    assert "Windows Temp" in sizes
    assert sizes["Windows Temp"] == 1024


def test_format_size() -> None:
    assert cleaner_cache._format_size(500) == "500 B"
    assert "KB" in cleaner_cache._format_size(2048)
    assert "MB" in cleaner_cache._format_size(5 * 1024 * 1024)
    assert "GB" in cleaner_cache._format_size(3 * 1024 * 1024 * 1024)


def test_full_clean_scan_only(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cleaner_cache, "WINDOWS_TEMP", tmp_path)
    monkeypatch.setattr(cleaner_cache, "BROWSER_CACHES", {})
    monkeypatch.setattr(cleaner_cache, "THUMBNAILS", tmp_path / "nonexistent")

    result = cleaner_cache.run_full_clean(scan_only=True, quiet=True)
    assert result == {}
