from pathlib import Path
import json
import sys
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import organizer


@pytest.mark.parametrize(
    ("ext", "expected"),
    [
        (".pdf", "Docs"),
        (".PDF", "Docs"),
        (".csv", "Docs"),
        (".png", "Images"),
        (".heic", "Images"),
        (".zip", "Archives"),
        (".tar", "Archives"),
        (".exe", "Installers"),
        (".py", "Code"),
        (".ts", "Code"),
        (".yaml", "Code"),
        (".mp4", "Videos"),
        (".mkv", "Videos"),
        (".mp3", "Audio"),
        (".flac", "Audio"),
        (".ttf", "Fonts"),
        (".woff2", "Fonts"),
        (".epub", "Ebooks"),
        (".psd", "3D & Design"),
        (".stl", "3D & Design"),
        (".torrent", "Torrents"),
        (".iso", "Others"),
    ],
)
def test_get_category(ext: str, expected: str) -> None:
    assert organizer.get_category(ext) == expected


def test_get_unique_path_avoids_overwrite(tmp_path: Path) -> None:
    first = tmp_path / "relatorio.pdf"
    first.write_text("v1", encoding="utf-8")

    unique_1 = organizer.get_unique_path(first)
    assert unique_1 == tmp_path / "relatorio_1.pdf"

    unique_1.write_text("v2", encoding="utf-8")
    unique_2 = organizer.get_unique_path(first)
    assert unique_2 == tmp_path / "relatorio_2.pdf"


def test_organize_folder_dry_run_does_not_move(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    notified = []
    monkeypatch.setattr(organizer, "notify_user", lambda **kwargs: notified.append(kwargs))

    pdf = tmp_path / "prova.pdf"
    pdf.write_text("conteudo", encoding="utf-8")

    count = organizer.organize_folder(tmp_path, dry_run=True, quiet=False, notify=True)

    assert count == 1
    assert pdf.exists()
    assert not (tmp_path / "Docs" / "prova.pdf").exists()
    assert notified == []


def test_organize_folder_moves_and_skips_temp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    notified = []
    monkeypatch.setattr(organizer, "notify_user", lambda **kwargs: notified.append(kwargs))

    (tmp_path / "foto.png").write_bytes(b"img")
    (tmp_path / "instalador.msi").write_bytes(b"msi")
    (tmp_path / "parcial.crdownload").write_bytes(b"tmp")
    (tmp_path / "~$rascunho.docx").write_bytes(b"lock")

    count = organizer.organize_folder(tmp_path, dry_run=False, quiet=True, notify=True)

    assert count == 2
    assert (tmp_path / "Images" / "foto.png").exists()
    assert (tmp_path / "Installers" / "instalador.msi").exists()
    assert (tmp_path / "parcial.crdownload").exists()
    assert (tmp_path / "~$rascunho.docx").exists()
    assert len(notified) == 1


def test_organize_folder_quiet_without_notify_suppresses_popup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notified = []
    monkeypatch.setattr(organizer, "notify_user", lambda **kwargs: notified.append(kwargs))

    (tmp_path / "notas.txt").write_text("oi", encoding="utf-8")

    count = organizer.organize_folder(tmp_path, dry_run=False, quiet=True, notify=False)

    assert count == 1
    assert (tmp_path / "Docs" / "notas.txt").exists()
    assert notified == []


def test_organize_creates_manifest_and_undo_restores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(organizer, "notify_user", lambda **kwargs: None)
    monkeypatch.setattr(organizer, "MANIFEST_FILE", tmp_path / "last_run.json")

    (tmp_path / "relatorio.pdf").write_text("pdf", encoding="utf-8")
    (tmp_path / "foto.png").write_bytes(b"img")

    count = organizer.organize_folder(tmp_path, dry_run=False, quiet=True)
    assert count == 2
    assert (tmp_path / "Docs" / "relatorio.pdf").exists()
    assert (tmp_path / "Images" / "foto.png").exists()

    manifest = tmp_path / "last_run.json"
    assert manifest.exists()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    assert len(data["moves"]) == 2

    restored = organizer.undo_last_run()
    assert restored == 2
    assert (tmp_path / "relatorio.pdf").exists()
    assert (tmp_path / "foto.png").exists()


def test_organize_moves_new_categories(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(organizer, "notify_user", lambda **kwargs: None)

    (tmp_path / "video.mp4").write_bytes(b"vid")
    (tmp_path / "musica.mp3").write_bytes(b"audio")
    (tmp_path / "fonte.ttf").write_bytes(b"font")
    (tmp_path / "livro.epub").write_bytes(b"book")

    count = organizer.organize_folder(tmp_path, dry_run=False, quiet=True)
    assert count == 4
    assert (tmp_path / "Videos" / "video.mp4").exists()
    assert (tmp_path / "Audio" / "musica.mp3").exists()
    assert (tmp_path / "Fonts" / "fonte.ttf").exists()
    assert (tmp_path / "Ebooks" / "livro.epub").exists()
