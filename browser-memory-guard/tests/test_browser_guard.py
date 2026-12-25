import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import browser_guard


def test_format_size():
    assert browser_guard._format_size(500) == "500 B"
    assert "MB" in browser_guard._format_size(5 * 1024 * 1024)
    assert "GB" in browser_guard._format_size(2 * 1024**3)


def test_browsers_config():
    assert "chrome" in browser_guard.BROWSERS
    assert "msedge" in browser_guard.BROWSERS
    assert "firefox" in browser_guard.BROWSERS


def test_get_browser_stats():
    stats = browser_guard.get_browser_stats()
    assert isinstance(stats, list)
    for s in stats:
        assert "name" in s
        assert "processes" in s
        assert "total_rss" in s
        assert "estimated_tabs" in s


def test_kill_nonexistent_browser():
    result = browser_guard.kill_browser("brave", dry_run=True)
    assert not result.get("killed", True)


def test_generate_report(tmp_path, monkeypatch):
    monkeypatch.setattr(browser_guard, "REPORT_FILE", tmp_path / "report.md")
    stats = [
        {"name": "Google Chrome", "key": "chrome", "processes": 15, "estimated_tabs": 14,
         "total_rss": 2 * 1024**3, "total_rss_fmt": "2.00 GB", "total_cpu": 12.5, "pids": []},
        {"name": "Microsoft Edge", "key": "msedge", "processes": 5, "estimated_tabs": 4,
         "total_rss": 500 * 1024**2, "total_rss_fmt": "500.0 MB", "total_cpu": 3.1, "pids": []},
    ]
    browser_guard.generate_report(stats)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Google Chrome" in report
    assert "Microsoft Edge" in report
    assert "2.00 GB" in report
