import argparse
from datetime import datetime
import json
import logging
from pathlib import Path
import shutil
import sys
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "organizer.log"
ICON_FILE = BASE_DIR / "assets" / "icon.png"
MANIFEST_FILE = BASE_DIR / "last_run.json"

DEFAULT_DOWNLOADS_FOLDER = Path.home() / "Downloads"
DEFAULT_DRY_RUN = False
NOTIFY_ON_EMPTY = False
USER_TAG = "Vitória"

CATEGORIES = {
    "Docs": [".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".md", ".odt", ".ods", ".odp", ".csv", ".rtf"],
    "Images": [".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp", ".ico", ".tiff", ".raw", ".heic"],
    "Videos": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"],
    "Audio": [".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"],
    "Installers": [".exe", ".msi", ".msix", ".appx"],
    "Code": [".py", ".java", ".sql", ".html", ".css", ".js", ".json", ".ts", ".tsx", ".jsx", ".c", ".cpp", ".h", ".rs", ".go", ".rb", ".php", ".sh", ".bat", ".ps1", ".yaml", ".yml", ".toml", ".xml"],
    "Fonts": [".ttf", ".otf", ".woff", ".woff2", ".eot"],
    "Data": [".db", ".sqlite", ".sql", ".bak", ".log", ".dat"],
    "3D & Design": [".psd", ".ai", ".fig", ".sketch", ".xd", ".blend", ".obj", ".stl", ".fbx", ".step"],
    "Ebooks": [".epub", ".mobi", ".azw3", ".djvu"],
    "Torrents": [".torrent", ".magnet"],
}

TEMP_EXTENSIONS = {".crdownload", ".part", ".tmp"}

logger = logging.getLogger(__name__)


def setup_logging(quiet: bool = False) -> None:
    handlers: list[logging.Handler] = [
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
    if not quiet:
        handlers.append(logging.StreamHandler())

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=handlers,
        force=True,
    )


def get_category(extension: str) -> str:
    extension = extension.lower()
    for folder_name, extensions in CATEGORIES.items():
        if extension in extensions:
            return folder_name
    return "Others"


def get_unique_path(destination: Path) -> Path:
    if not destination.exists():
        return destination

    counter = 1
    while True:
        new_name = f"{destination.stem}_{counter}{destination.suffix}"
        candidate = destination.parent / new_name
        if not candidate.exists():
            return candidate
        counter += 1


def build_cute_message(moved_count: int, error_count: int, summary: dict[str, int]) -> tuple[str, str]:
    if moved_count == 0 and error_count == 0:
        return (
            f"Tudo clean por aqui, {USER_TAG}!",
            "Nenhum arquivo novo precisou ser organizado hoje.",
        )

    top_parts = [f"{qty} {cat.lower()}" for cat, qty in list(summary.items())[:3]]
    breakdown = ", ".join(top_parts)

    title = "Downloads organizados com sucesso :3"
    if error_count == 0:
        msg = (
            f"Oi {USER_TAG}! Separei {moved_count} arquivo(s) "
            f"({breakdown}) para você bb."
        )
    else:
        msg = (
            f"Oi {USER_TAG}! Guardei {moved_count} arquivo(s) ({breakdown}), "
            f"mas {error_count} ficaram travados bb, olha o organizer.log."
        )
    return title, msg


def save_manifest(moves: list[dict[str, str]]) -> None:
    manifest = {
        "timestamp": datetime.now().isoformat(),
        "moves": moves,
    }
    MANIFEST_FILE.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Manifesto salvo em {MANIFEST_FILE} ({len(moves)} movimentações)")


def undo_last_run() -> int:
    if not MANIFEST_FILE.exists():
        logger.error("Nenhum manifesto encontrado. Nada para desfazer.")
        return 0

    manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
    moves = manifest.get("moves", [])
    restored = 0

    for entry in reversed(moves):
        src = Path(entry["to"])
        dst = Path(entry["from"])
        if not src.exists():
            logger.warning(f"[UNDO] Arquivo não encontrado: {src}")
            continue
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            logger.info(f"[UNDO] {src.name} -> {dst.parent.name}/")
            restored += 1
        except OSError as exc:
            logger.error(f"[UNDO ERROR] {src.name}: {exc}")

    MANIFEST_FILE.unlink(missing_ok=True)
    logger.info(f"Undo concluído | {restored}/{len(moves)} restaurados")
    return restored


def organize_folder(
    folder: Path,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
) -> int:
    if not folder.exists():
        logger.error(f"Pasta não encontrada: {folder}")
        return 0

    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"Iniciando execução em {run_started} | folder={folder} | dry_run={dry_run}")

    moved_count = 0
    error_count = 0
    summary: dict[str, int] = {}
    moves: list[dict[str, str]] = []

    for item in folder.iterdir():
        if not item.is_file():
            continue

        suffix = item.suffix.lower()
        if (
            item.name == "desktop.ini"
            or item.name.startswith("~$")
            or suffix in TEMP_EXTENSIONS
        ):
            continue

        category = get_category(suffix)
        target_folder = folder / category
        target_path = get_unique_path(target_folder / item.name)

        if dry_run:
            logger.info(f"[DRY RUN] {item.name} -> {category}/{target_path.name}")
            summary[category] = summary.get(category, 0) + 1
            moved_count += 1
            continue

        try:
            target_folder.mkdir(exist_ok=True)
            original_path = str(item)
            shutil.move(str(item), str(target_path))
            logger.info(f"[MOVED] {item.name} -> {category}/{target_path.name}")
            moves.append({"from": original_path, "to": str(target_path)})
            summary[category] = summary.get(category, 0) + 1
            moved_count += 1
        except OSError as exc:
            error_count += 1
            logger.error(f"[ERROR] {item.name}: {exc}")

    if moves:
        save_manifest(moves)

    logger.info(f"Finalizado | processados={moved_count} | erros={error_count}")

    should_notify = (
        (not dry_run)
        and (not quiet or notify)
        and (moved_count > 0 or NOTIFY_ON_EMPTY)
    )
    if should_notify:
        title, msg = build_cute_message(moved_count, error_count, summary)
        notify_user(
            title=title,
            message=msg,
            open_folder=folder,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Organizador de Downloads",
            action_label="Abrir pasta",
        )

    return moved_count


def watch_folder(folder: Path, quiet: bool = False, notify: bool = False) -> None:
    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler, FileCreatedEvent
    except ImportError:
        logger.error("watchdog não instalado. Rode: pip install watchdog")
        return

    class _Handler(FileSystemEventHandler):
        def __init__(self) -> None:
            self._cooldown: dict[str, float] = {}

        def on_created(self, event: FileCreatedEvent) -> None:
            if event.is_directory:
                return
            path = Path(event.src_path)
            if path.parent != folder:
                return
            now = time.time()
            if now - self._cooldown.get(str(path), 0) < 2:
                return
            self._cooldown[str(path)] = now
            time.sleep(1)
            if path.exists() and path.suffix.lower() not in TEMP_EXTENSIONS:
                logger.info(f"[WATCH] Novo arquivo detectado: {path.name}")
                organize_folder(folder, dry_run=False, quiet=quiet, notify=notify)

    observer = Observer()
    observer.schedule(_Handler(), str(folder), recursive=False)
    observer.start()
    logger.info(f"Monitorando {folder} em tempo real (Ctrl+C para parar)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Organiza arquivos de uma pasta em subpastas por categoria."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=DEFAULT_DRY_RUN,
        help="Simula a organização sem mover arquivos nem exibir notificação.",
    )
    parser.add_argument(
        "--folder",
        type=Path,
        default=DEFAULT_DOWNLOADS_FOLDER,
        help="Caminho da pasta a organizar (padrão: ~/Downloads).",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suprime saída no console (mantém o log em arquivo).",
    )
    parser.add_argument(
        "--notify",
        action="store_true",
        help="Força exibição da notificação mesmo quando --quiet estiver ativo.",
    )
    parser.add_argument(
        "--undo",
        action="store_true",
        help="Desfaz a última organização, restaurando arquivos ao local original.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Monitora a pasta em tempo real e organiza novos arquivos automaticamente.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)

    if args.undo:
        undo_last_run()
    elif args.watch:
        watch_folder(
            folder=args.folder.expanduser().resolve(),
            quiet=args.quiet,
            notify=args.notify,
        )
    else:
        organize_folder(
            folder=args.folder.expanduser().resolve(),
            dry_run=args.dry_run,
            quiet=args.quiet,
            notify=args.notify,
        )
