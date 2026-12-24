from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import startup_optimizer


def test_classify_known_safe_to_disable() -> None:
    assert startup_optimizer.classify_item("Spotify") == "desativável"
    assert startup_optimizer.classify_item("Discord") == "desativável"
    assert startup_optimizer.classify_item("Steam") == "desativável"
    assert startup_optimizer.classify_item("OneDrive") == "desativável"


def test_classify_known_essential() -> None:
    assert startup_optimizer.classify_item("SecurityHealth") == "essencial"
    assert startup_optimizer.classify_item("Windows Defender") == "essencial"


def test_classify_unknown_as_evaluate() -> None:
    assert startup_optimizer.classify_item("MeuAppCustom") == "avaliar"
    assert startup_optimizer.classify_item("RandomTool123") == "avaliar"


def test_get_startup_items_returns_list() -> None:
    items = startup_optimizer.get_startup_items()
    assert isinstance(items, list)
    for item in items:
        assert "name" in item
        assert "command" in item
        assert "source" in item
        assert "type" in item


def test_audit_startup_classifies_all(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_items = [
        {"name": "Spotify", "command": "spotify.exe", "source": "HKCU", "type": "registry"},
        {"name": "SecurityHealth", "command": "health.exe", "source": "HKLM", "type": "registry"},
        {"name": "CustomApp", "command": "custom.exe", "source": "folder", "type": "folder"},
    ]
    monkeypatch.setattr(startup_optimizer, "get_startup_items", lambda: fake_items)

    items = startup_optimizer.audit_startup(quiet=True)
    classifications = {i["name"]: i["classification"] for i in items}
    assert classifications["Spotify"] == "desativável"
    assert classifications["SecurityHealth"] == "essencial"
    assert classifications["CustomApp"] == "avaliar"


def test_report_generation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(startup_optimizer, "REPORT_FILE", tmp_path / "report.md")
    fake_items = [
        {"name": "Discord", "command": "discord.exe", "source": "HKCU", "type": "registry"},
    ]
    monkeypatch.setattr(startup_optimizer, "get_startup_items", lambda: fake_items)

    items = startup_optimizer.audit_startup(quiet=True, report=True)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Discord" in report
    assert "Sugestões de desativação" in report
