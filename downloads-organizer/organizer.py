import argparse
from datetime import datetime
import logging
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "organizer.log"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

DEFAULT_DOWNLOADS_FOLDER = Path.home() / "Downloads"
DEFAULT_DRY_RUN = False
NOTIFY_ON_EMPTY = False
USER_TAG = "Vitória"

CATEGORIES = {
    "Docs": [".pdf", ".docx", ".doc", ".xlsx", ".pptx", ".txt", ".md"],
    "Images": [".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"],
    "Archives": [".zip", ".rar", ".7z"],
    "Installers": [".exe", ".msi"],
    "Code": [".py", ".java", ".sql", ".html", ".css", ".js", ".json"],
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
            shutil.move(str(item), str(target_path))
            logger.info(f"[MOVED] {item.name} -> {category}/{target_path.name}")
            summary[category] = summary.get(category, 0) + 1
            moved_count += 1
        except OSError as exc:
            error_count += 1
            logger.error(f"[ERROR] {item.name}: {exc}")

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
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    organize_folder(
        folder=args.folder.expanduser().resolve(),
        dry_run=args.dry_run,
        quiet=args.quiet,
        notify=args.notify,
    )
