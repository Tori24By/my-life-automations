import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import recycle_bin


def test_format_size():
    assert recycle_bin._format_size(500) == "500 B"
    assert "KB" in recycle_bin._format_size(2048)
    assert "MB" in recycle_bin._format_size(5 * 1024 * 1024)
    assert "GB" in recycle_bin._format_size(2 * 1024**3)


def test_generate_report(tmp_path, monkeypatch):
    monkeypatch.setattr(recycle_bin, "REPORT_FILE", tmp_path / "report.md")
    info = {
        "count": 3,
        "size": 1024 * 1024,
        "size_fmt": "1.0 MB",
        "items": [
            {"name": "big_file.zip", "size": 500000, "type": "ZIP Archive"},
            {"name": "photo.jpg", "size": 300000, "type": "JPEG Image"},
        ],
    }
    recycle_bin.generate_report(info)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "big_file.zip" in report
    assert "1.0 MB" in report


def test_generate_report_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(recycle_bin, "REPORT_FILE", tmp_path / "report.md")
    info = {"count": 0, "size": 0, "size_fmt": "0 B", "items": []}
    recycle_bin.generate_report(info)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "vazia" in report.lower()


def test_get_recycle_bin_info():
    info = recycle_bin.get_recycle_bin_info()
    assert "count" in info
    assert "size" in info
    assert "items" in info
