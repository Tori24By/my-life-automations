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


def test_get_top_files_finds_largest(tmp_path: Path) -> None:
    (tmp_path / "small.txt").write_bytes(b"x" * 10)
    (tmp_path / "big.bin").write_bytes(b"y" * 5000)
    (tmp_path / "medium.dat").write_bytes(b"z" * 500)

    top = sentinel.get_top_files(tmp_path, top_n=2)
    assert len(top) == 2
    assert top[0][0].name == "big.bin"
    assert top[1][0].name == "medium.dat"


def test_save_and_show_history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    history_file = tmp_path / "test_history.csv"
    monkeypatch.setattr(sentinel, "HISTORY_FILE", history_file)

    stats1 = {"total_gb": 500.0, "used_gb": 400.0, "free_gb": 100.0, "free_pct": 20.0}
    stats2 = {"total_gb": 500.0, "used_gb": 420.0, "free_gb": 80.0, "free_pct": 16.0}

    sentinel.save_history(stats1)
    sentinel.save_history(stats2)

    assert history_file.exists()
    rows = sentinel.show_history(last_n=10)
    assert len(rows) == 2
    assert float(rows[0]["free_pct"]) == 20.0
    assert float(rows[1]["free_pct"]) == 16.0


def test_format_size() -> None:
    assert sentinel._format_size(500) == "500 B"
    assert "KB" in sentinel._format_size(2048)
    assert "MB" in sentinel._format_size(5 * 1024 * 1024)
    assert "GB" in sentinel._format_size(3 * 1024 * 1024 * 1024)
