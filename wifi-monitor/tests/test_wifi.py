from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import wifi_monitor


def test_save_and_show_history(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(wifi_monitor, "HISTORY_FILE", tmp_path / "history.csv")

    wifi = {"ssid": "MinhaRede", "signal": 85}
    ping = {"host": "8.8.8.8", "reachable": True, "avg_ms": 20, "loss_pct": 0}

    wifi_monitor.save_history(wifi, ping)
    wifi_monitor.save_history({"ssid": "MinhaRede", "signal": 40}, {"host": "8.8.8.8", "reachable": False})

    rows = wifi_monitor.show_history(last_n=10)
    assert len(rows) == 2
    assert rows[0]["ssid"] == "MinhaRede"
    assert rows[1]["reachable"] == "False"


def test_run_monitor_alerts_on_weak_signal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(wifi_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(wifi_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(wifi_monitor, "get_wifi_info", lambda: {"ssid": "Fraca", "signal": 30})
    monkeypatch.setattr(wifi_monitor, "ping_host", lambda host="8.8.8.8": {
        "host": host, "reachable": True, "avg_ms": 150, "loss_pct": 0,
    })

    result = wifi_monitor.run_monitor(quiet=True, notify=True)
    assert any("fraco" in a.lower() for a in result["alerts"])
    assert any("latência" in a.lower() for a in result["alerts"])


def test_run_monitor_no_alerts_when_ok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(wifi_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(wifi_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(wifi_monitor, "get_wifi_info", lambda: {"ssid": "Boa", "signal": 90})
    monkeypatch.setattr(wifi_monitor, "ping_host", lambda host="8.8.8.8": {
        "host": host, "reachable": True, "avg_ms": 15, "loss_pct": 0,
    })

    result = wifi_monitor.run_monitor(quiet=True)
    assert result["alerts"] == []


def test_run_monitor_disconnected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(wifi_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(wifi_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(wifi_monitor, "get_wifi_info", lambda: None)
    monkeypatch.setattr(wifi_monitor, "ping_host", lambda host="8.8.8.8": {
        "host": host, "reachable": False,
    })

    result = wifi_monitor.run_monitor(quiet=True, notify=True)
    assert any("sem conexão" in a.lower() for a in result["alerts"])


def test_report_generation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(wifi_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(wifi_monitor, "REPORT_FILE", tmp_path / "report.md")
    monkeypatch.setattr(wifi_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(wifi_monitor, "get_wifi_info", lambda: {"ssid": "MinhaRede", "signal": 70, "band": "5 GHz"})
    monkeypatch.setattr(wifi_monitor, "ping_host", lambda host="8.8.8.8": {
        "host": host, "reachable": True, "avg_ms": 25, "loss_pct": 0,
    })

    wifi_monitor.run_monitor(quiet=True, report=True)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "MinhaRede" in report
    assert "70%" in report
