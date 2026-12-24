from datetime import datetime
import os
from pathlib import Path
import sys
import time
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import auto_backup


def test_backup_copies_new_files(tmp_path: Path) -> None:
    src = tmp_path / "source"
    dst = tmp_path / "dest"
    src.mkdir()
    (src / "doc.txt").write_text("hello", encoding="utf-8")
    (src / "sub").mkdir()
    (src / "sub" / "nested.txt").write_text("world", encoding="utf-8")

    copied, skipped, bytes_copied = auto_backup.backup_folder(src, dst)
    assert copied == 2
    assert skipped == 0
    assert (dst / "doc.txt").exists()
    assert (dst / "sub" / "nested.txt").exists()


def test_backup_skips_unchanged(tmp_path: Path) -> None:
    src = tmp_path / "source"
    dst = tmp_path / "dest"
    src.mkdir()
    dst.mkdir()
    (src / "doc.txt").write_text("hello", encoding="utf-8")
    (dst / "doc.txt").write_text("hello", encoding="utf-8")

    time.sleep(0.05)
    os.utime(dst / "doc.txt")

    copied, skipped, _ = auto_backup.backup_folder(src, dst)
    assert copied == 0
    assert skipped == 1


def test_backup_ignores_pycache_and_tmp(tmp_path: Path) -> None:
    src = tmp_path / "source"
    dst = tmp_path / "dest"
    src.mkdir()
    (src / "ok.txt").write_text("keep", encoding="utf-8")
    pycache = src / "__pycache__"
    pycache.mkdir()
    (pycache / "mod.pyc").write_bytes(b"bytecode")
    (src / "partial.crdownload").write_bytes(b"tmp")

    copied, _, _ = auto_backup.backup_folder(src, dst)
    assert copied == 1
    assert (dst / "ok.txt").exists()
    assert not (dst / "__pycache__").exists()


def test_dry_run_does_not_copy(tmp_path: Path) -> None:
    src = tmp_path / "source"
    dst = tmp_path / "dest"
    src.mkdir()
    (src / "doc.txt").write_text("hello", encoding="utf-8")

    copied, _, _ = auto_backup.backup_folder(src, dst, dry_run=True)
    assert copied == 1
    assert not dst.exists()


def test_run_backup_full(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auto_backup, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(auto_backup, "REPORT_FILE", tmp_path / "report.md")

    src = tmp_path / "MyDocs"
    src.mkdir()
    (src / "file1.txt").write_text("content", encoding="utf-8")
    (src / "file2.pdf").write_bytes(b"pdf-content")

    dest = tmp_path / "backups"
    result = auto_backup.run_backup(sources=[src], dest=dest, quiet=True, report=True)

    assert result["total_copied"] == 2
    assert (tmp_path / "report.md").exists()


def test_format_size() -> None:
    assert auto_backup._format_size(500) == "500 B"
    assert "MB" in auto_backup._format_size(5 * 1024 * 1024)
