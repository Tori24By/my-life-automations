from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import process_sentinel


def test_format_size() -> None:
    assert process_sentinel._format_size(500) == "500 B"
    assert "KB" in process_sentinel._format_size(2048)
    assert "MB" in process_sentinel._format_size(5 * 1024 * 1024)


def test_check_alerts_with_mocked_stats(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        process_sentinel, "get_system_stats",
        lambda: {"cpu_pct": 90.0, "ram_total_gb": 16.0, "ram_used_gb": 14.0, "ram_pct": 87.5},
    )
    alerts = process_sentinel.check_alerts(cpu_threshold=80, ram_threshold=80)
    assert alerts["cpu_alert"] is True
    assert alerts["ram_alert"] is True


def test_check_alerts_no_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        process_sentinel, "get_system_stats",
        lambda: {"cpu_pct": 30.0, "ram_total_gb": 16.0, "ram_used_gb": 6.0, "ram_pct": 37.5},
    )
    alerts = process_sentinel.check_alerts(cpu_threshold=80, ram_threshold=80)
    assert alerts["cpu_alert"] is False
    assert alerts["ram_alert"] is False


def test_get_top_processes_returns_list() -> None:
    if not process_sentinel.HAS_PSUTIL:
        pytest.skip("psutil not installed")
    procs = process_sentinel.get_top_processes(top_n=5)
    assert isinstance(procs, list)
    assert len(procs) <= 5
    for p in procs:
        assert "pid" in p
        assert "name" in p
        assert "ram_bytes" in p


def test_report_generation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(process_sentinel, "REPORT_FILE", tmp_path / "report.md")
    monkeypatch.setattr(process_sentinel, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(
        process_sentinel, "get_system_stats",
        lambda: {"cpu_pct": 50.0, "ram_total_gb": 16.0, "ram_used_gb": 8.0, "ram_pct": 50.0},
    )
    monkeypatch.setattr(
        process_sentinel, "get_top_processes",
        lambda top_n, by="memory": [
            {"pid": 1, "name": "chrome.exe", "cpu_pct": 20.0, "ram_bytes": 500 * 1024 * 1024},
        ],
    )

    result = process_sentinel.run_sentinel(quiet=True, report=True)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "chrome.exe" in report
    assert "CPU" in report
