import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import ram_liberator


def test_format_size():
    assert ram_liberator._format_size(500) == "500 B"
    assert "KB" in ram_liberator._format_size(2048)
    assert "MB" in ram_liberator._format_size(5 * 1024 * 1024)
    assert "GB" in ram_liberator._format_size(2 * 1024**3)


def test_get_memory_info():
    info = ram_liberator.get_memory_info()
    assert "total" in info
    assert "percent" in info
    assert info["percent"] > 0


def test_list_heavy_processes():
    procs = ram_liberator.list_heavy_processes(threshold_mb=1, top_n=5)
    assert isinstance(procs, list)
    if procs:
        assert "pid" in procs[0]
        assert "name" in procs[0]
        assert "rss" in procs[0]


def test_protected_processes_flagged():
    procs = ram_liberator.list_heavy_processes(threshold_mb=1, top_n=50)
    protected = [p for p in procs if p["protected"]]
    for p in protected:
        assert p["name"].lower() in ram_liberator.PROTECTED_PROCESSES


def test_kill_nonexistent():
    result = ram_liberator.kill_process(999999)
    assert not result["killed"]


def test_generate_report(tmp_path, monkeypatch):
    monkeypatch.setattr(ram_liberator, "REPORT_FILE", tmp_path / "report.md")
    mem_info = {"total_fmt": "8.0 GB", "used_fmt": "5.0 GB", "available_fmt": "3.0 GB", "percent": 62.5}
    procs = [
        {"name": "chrome.exe", "pid": 1234, "rss": 500*1024*1024, "rss_fmt": "500.0 MB", "cpu": 5.2, "status": "running", "protected": False},
        {"name": "svchost.exe", "pid": 500, "rss": 200*1024*1024, "rss_fmt": "200.0 MB", "cpu": 1.0, "status": "running", "protected": True},
    ]
    ram_liberator.generate_report(mem_info, procs)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "chrome.exe" in report
    assert "svchost.exe" in report
    assert "PROTEGIDO" in report.lower() or "*" in report
