from datetime import datetime, timedelta
import os
from pathlib import Path
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import cleaner


def test_detects_duplicates_by_sha256_and_moves_to_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notified = []
    monkeypatch.setattr(cleaner, "notify_user", lambda **kwargs: notified.append(kwargs))

    original = tmp_path / "boleto.pdf"
    copy = tmp_path / "boleto_copia.pdf"
    different = tmp_path / "outro.pdf"

    original.write_bytes(b"conteudo-identico-123")
    copy.write_bytes(b"conteudo-identico-123")
    different.write_bytes(b"conteudo-diferente-456")

    dups, orphans = cleaner.clean_folder(tmp_path, dry_run=False, quiet=True, notify=True)

    assert dups == 1
    assert orphans == 0
    assert original.exists()
    assert different.exists()
    assert (tmp_path / "_Review" / "duplicates" / "boleto_copia.pdf").exists()
    assert len(notified) == 1


def test_moves_old_orphans_and_keeps_recent_ones(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notified = []
    monkeypatch.setattr(cleaner, "notify_user", lambda **kwargs: notified.append(kwargs))

    old_part = tmp_path / "antigo.crdownload"
    recent_part = tmp_path / "recente.part"
    old_part.write_bytes(b"parcial")
    recent_part.write_bytes(b"baixando")

    old_ts = (datetime.now() - timedelta(days=5)).timestamp()
    os.utime(old_part, (old_ts, old_ts))

    dups, orphans = cleaner.clean_folder(
        tmp_path, orphan_days=3, dry_run=False, quiet=True, notify=False
    )

    assert dups == 0
    assert orphans == 1
    assert (tmp_path / "_Review" / "orphans" / "antigo.crdownload").exists()
    assert recent_part.exists()
    assert notified == []


def test_dry_run_does_not_move_anything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notified = []
    monkeypatch.setattr(cleaner, "notify_user", lambda **kwargs: notified.append(kwargs))

    a = tmp_path / "a.zip"
    b = tmp_path / "b.zip"
    a.write_bytes(b"mesmo-zip")
    b.write_bytes(b"mesmo-zip")

    dups, orphans = cleaner.clean_folder(tmp_path, dry_run=True, quiet=False, notify=True)

    assert dups == 1
    assert orphans == 0
    assert a.exists()
    assert b.exists()
    assert not (tmp_path / "_Review").exists()
    assert notified == []


def test_size_prefilter_skips_unique_sizes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cleaner, "notify_user", lambda **kwargs: None)

    (tmp_path / "unique_small.txt").write_bytes(b"a")
    (tmp_path / "unique_medium.txt").write_bytes(b"ab")
    (tmp_path / "unique_large.txt").write_bytes(b"abc")

    dups, orphans = cleaner.clean_folder(tmp_path, dry_run=False, quiet=True)
    assert dups == 0
    assert orphans == 0


def test_report_generation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cleaner, "notify_user", lambda **kwargs: None)
    report_file = tmp_path / "report.md"
    monkeypatch.setattr(cleaner, "REPORT_FILE", report_file)

    (tmp_path / "orig.pdf").write_bytes(b"conteudo")
    (tmp_path / "copia.pdf").write_bytes(b"conteudo")

    dups, _ = cleaner.clean_folder(tmp_path, dry_run=False, quiet=True, report=True)
    assert dups == 1
    assert report_file.exists()
    content = report_file.read_text(encoding="utf-8")
    assert "Duplicatas encontradas" in content
    assert "orig.pdf" in content or "copia.pdf" in content


def test_purge_review_deletes_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cleaner, "notify_user", lambda **kwargs: None)

    review = tmp_path / "_Review" / "duplicates"
    review.mkdir(parents=True)
    (review / "lixo.pdf").write_bytes(b"conteudo")
    (review / "lixo2.pdf").write_bytes(b"conteudo2")

    count = cleaner.purge_review(tmp_path, quiet=True)
    assert count == 2
    assert not (tmp_path / "_Review").exists()
