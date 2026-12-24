from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import battery_monitor


def test_save_and_show_history(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(battery_monitor, "HISTORY_FILE", tmp_path / "history.csv")

    status = {"percent": 75, "plugged": True, "secs_left": -1}
    health = {"design_capacity": 50000, "full_charge_capacity": 45000, "health_pct": 90.0, "status": "OK"}

    battery_monitor.save_history(status, health)
    battery_monitor.save_history({"percent": 60, "plugged": False, "secs_left": 3600}, health)

    rows = battery_monitor.show_history(last_n=10)
    assert len(rows) == 2
    assert rows[0]["percent"] == "75"
    assert rows[1]["plugged"] == "False"


def test_run_monitor_with_mocked_battery(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(battery_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(battery_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(
        battery_monitor, "get_battery_status",
        lambda: {"percent": 15, "plugged": False, "secs_left": 1800},
    )
    monkeypatch.setattr(battery_monitor, "get_battery_health", lambda: {
        "design_capacity": 50000, "full_charge_capacity": 25000, "health_pct": 50.0, "status": "OK",
    })

    result = battery_monitor.run_monitor(quiet=True, notify=True)
    assert len(result["alerts"]) >= 1
    assert any("baixa" in a.lower() for a in result["alerts"])
    assert any("degradada" in a.lower() for a in result["alerts"])


def test_run_monitor_no_alert_when_ok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(battery_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(battery_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(
        battery_monitor, "get_battery_status",
        lambda: {"percent": 65, "plugged": False, "secs_left": 7200},
    )
    monkeypatch.setattr(battery_monitor, "get_battery_health", lambda: {
        "design_capacity": 50000, "full_charge_capacity": 47000, "health_pct": 94.0, "status": "OK",
    })

    result = battery_monitor.run_monitor(quiet=True)
    assert result["alerts"] == []


def test_report_generation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(battery_monitor, "HISTORY_FILE", tmp_path / "history.csv")
    monkeypatch.setattr(battery_monitor, "REPORT_FILE", tmp_path / "report.md")
    monkeypatch.setattr(battery_monitor, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(
        battery_monitor, "get_battery_status",
        lambda: {"percent": 50, "plugged": True, "secs_left": -1},
    )
    monkeypatch.setattr(battery_monitor, "get_battery_health", lambda: {
        "design_capacity": 50000, "full_charge_capacity": 45000, "health_pct": 90.0, "status": "OK",
    })

    battery_monitor.run_monitor(quiet=True, report=True)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Relatório de Bateria" in report
    assert "90.0%" in report


def test_no_battery_returns_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(battery_monitor, "get_battery_status", lambda: None)
    result = battery_monitor.run_monitor(quiet=True)
    assert result == {}
