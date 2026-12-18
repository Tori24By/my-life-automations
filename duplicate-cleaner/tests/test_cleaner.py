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
