import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import update_cleaner


def test_scan_target_existing(tmp_path):
    (tmp_path / "file1.tmp").write_bytes(b"\x00" * 500)
    (tmp_path / "file2.log").write_bytes(b"\x00" * 300)

    result = update_cleaner.scan_target(tmp_path)
    assert result["exists"]
    assert result["count"] == 2
    assert result["size"] == 800


def test_scan_target_nonexistent(tmp_path):
    result = update_cleaner.scan_target(tmp_path / "nope")
    assert not result["exists"]
    assert result["count"] == 0


def test_clean_target_dry_run(tmp_path):
    (tmp_path / "file.tmp").write_bytes(b"\x00" * 100)
    c, s = update_cleaner.clean_target(tmp_path, dry_run=True)
    assert c == 1
    assert s == 100
    assert (tmp_path / "file.tmp").exists()


def test_clean_target_real(tmp_path):
    (tmp_path / "file.tmp").write_bytes(b"\x00" * 200)
    c, s = update_cleaner.clean_target(tmp_path, dry_run=False)
    assert c == 1
    assert s == 200
    assert not (tmp_path / "file.tmp").exists()


def test_generate_report(tmp_path, monkeypatch):
    monkeypatch.setattr(update_cleaner, "REPORT_FILE", tmp_path / "report.md")
    results = [{"name": "Test Cache", "path": str(tmp_path), "exists": True, "count": 5, "size": 1024, "size_fmt": "1.0 KB"}]
    update_cleaner.generate_report(results)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Test Cache" in report
    assert "1.0 KB" in report


def test_format_size():
    assert update_cleaner._format_size(500) == "500 B"
    assert "MB" in update_cleaner._format_size(5 * 1024 * 1024)
