from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import sentinel


def test_get_top_subfolders_orders_descending(tmp_path: Path) -> None:
    small = tmp_path / "small"
    big = tmp_path / "big"
    small.mkdir()
    big.mkdir()

    (small / "a.bin").write_bytes(b"x" * 100)
    (big / "b.bin").write_bytes(b"y" * 5000)

    top = sentinel.get_top_subfolders(tmp_path, top_n=2)
    assert [p.name for p, _ in top] == ["big", "small"]


def test_run_sentinel_triggers_notify_when_below_threshold(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notified = []
    monkeypatch.setattr(sentinel, "notify_user", lambda **kwargs: notified.append(kwargs))
    monkeypatch.setattr(
        sentinel,
        "get_disk_stats",
        lambda _: {"total_gb": 500.0, "used_gb": 450.0, "free_gb": 50.0, "free_pct": 10.0},
    )

    alert = sentinel.run_sentinel(
        drive=tmp_path,
        scan_folder=tmp_path,
        min_free_pct=15.0,
        dry_run=False,
        quiet=True,
        notify=True,
    )

    assert alert is True
    assert len(notified) == 1


def test_run_sentinel_dry_run_suppresses_notify(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notified = []
    monkeypatch.setattr(sentinel, "notify_user", lambda **kwargs: notified.append(kwargs))
    monkeypatch.setattr(
        sentinel,
        "get_disk_stats",
        lambda _: {"total_gb": 500.0, "used_gb": 460.0, "free_gb": 40.0, "free_pct": 8.0},
    )

    alert = sentinel.run_sentinel(
        drive=tmp_path,
        scan_folder=tmp_path,
        min_free_pct=15.0,
        dry_run=True,
        quiet=False,
        notify=True,
    )

    assert alert is True
    assert notified == []
