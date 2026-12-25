import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import hunter


def test_scan_finds_large_files(tmp_path):
    big = tmp_path / "big.bin"
    big.write_bytes(b"\x00" * (2 * 1024 * 1024))
    small = tmp_path / "small.txt"
    small.write_text("hello")

    results = hunter.scan_large_files(tmp_path, min_size_mb=1, top_n=10)
    assert len(results) == 1
    assert results[0]["name"] == "big.bin"


def test_scan_respects_top_n(tmp_path):
    for i in range(5):
        f = tmp_path / f"file_{i}.bin"
        f.write_bytes(b"\x00" * (2 * 1024 * 1024))

    results = hunter.scan_large_files(tmp_path, min_size_mb=1, top_n=3)
    assert len(results) == 3


def test_folder_usage(tmp_path):
    sub = tmp_path / "subdir"
    sub.mkdir()
    (sub / "data.bin").write_bytes(b"\x00" * 1024)
    (tmp_path / "root.txt").write_text("hello")

    usage = hunter.folder_usage(tmp_path)
    assert len(usage) >= 1
    names = [u["folder"] for u in usage]
    assert "subdir" in names


def test_move_file(tmp_path):
    src = tmp_path / "move_me.txt"
    src.write_text("content")
    dest = tmp_path / "moved"

    assert hunter.move_file(str(src), dest)
    assert not src.exists()
    assert (dest / "move_me.txt").exists()


def test_delete_file(tmp_path):
    f = tmp_path / "delete_me.txt"
    f.write_bytes(b"\x00" * 100)

    ok, size = hunter.delete_file(str(f))
    assert ok
    assert size == 100
    assert not f.exists()


def test_generate_report(tmp_path, monkeypatch):
    monkeypatch.setattr(hunter, "REPORT_FILE", tmp_path / "report.md")
    files = [{"name": "test.bin", "size": 1024, "size_fmt": "1.0 KB", "ext": ".bin", "modified": "2026-01-01T00:00:00", "path": "/test.bin"}]
    folders = [{"folder": "sub", "size": 512, "size_fmt": "512 B"}]
    hunter.generate_report(files, folders, tmp_path)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "test.bin" in report
    assert "Maiores Arquivos" in report


def test_format_size():
    assert hunter._format_size(500) == "500 B"
    assert "KB" in hunter._format_size(2048)
    assert "MB" in hunter._format_size(5 * 1024 * 1024)
    assert "GB" in hunter._format_size(2 * 1024**3)
