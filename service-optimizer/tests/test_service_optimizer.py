import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import service_optimizer


def test_format_size():
    assert service_optimizer._format_size(500) == "500 B"
    assert "MB" in service_optimizer._format_size(5 * 1024 * 1024)


def test_known_heavy_services():
    assert "SysMain" in service_optimizer.KNOWN_HEAVY_SERVICES
    assert "WSearch" in service_optimizer.KNOWN_HEAVY_SERVICES
    assert service_optimizer.KNOWN_HEAVY_SERVICES["SysMain"]["safe_to_disable"]


def test_critical_services():
    assert "wuauserv" in service_optimizer.CRITICAL_SERVICES
    assert "WinDefend" in service_optimizer.CRITICAL_SERVICES


def test_get_running_services():
    services = service_optimizer.get_running_services()
    assert isinstance(services, list)
    if services:
        assert "name" in services[0]
        assert "display" in services[0]
        assert "critical" in services[0]


def test_generate_report(tmp_path, monkeypatch):
    monkeypatch.setattr(service_optimizer, "REPORT_FILE", tmp_path / "report.md")
    services = [
        {"name": "SysMain", "display": "SysMain", "start_type": "Automatic", "known_heavy": True,
         "impact": "alto", "desc": "Superfetch", "safe_to_disable": True, "critical": False},
        {"name": "wuauserv", "display": "Windows Update", "start_type": "Manual", "known_heavy": False,
         "impact": "desconhecido", "desc": "Windows Update", "safe_to_disable": False, "critical": True},
    ]
    service_optimizer.generate_report(services)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "SysMain" in report
    assert "wuauserv" in report
