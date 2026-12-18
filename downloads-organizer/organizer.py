from datetime import datetime
import logging
from pathlib import Path
import shutil

from notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "organizer.log"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

DOWNLOADS_FOLDER = Path.home() / "Downloads"
DRY_RUN = False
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

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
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


def organize_folder(folder: Path, dry_run: bool = True) -> int:
    if not folder.exists():
        logging.error(f"Pasta não encontrada: {folder}")
        return 0

    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logging.info(f"Iniciando execução em {run_started} | dry_run={dry_run}")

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
            logging.info(f"[DRY RUN] {item.name} -> {category}/{target_path.name}")
            summary[category] = summary.get(category, 0) + 1
            moved_count += 1
            continue

        try:
            target_folder.mkdir(exist_ok=True)
            shutil.move(str(item), str(target_path))
            logging.info(f"[MOVED] {item.name} -> {category}/{target_path.name}")
            summary[category] = summary.get(category, 0) + 1
            moved_count += 1
        except OSError as exc:
            error_count += 1
            logging.error(f"[ERROR] {item.name}: {exc}")

    logging.info(f"Finalizado | processados={moved_count} | erros={error_count}")

    if not dry_run and (moved_count > 0 or NOTIFY_ON_EMPTY):
        title, msg = build_cute_message(moved_count, error_count, summary)
        notify_user(
            title=title,
            message=msg,
            downloads_folder=DOWNLOADS_FOLDER,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
        )

    return moved_count


if __name__ == "__main__":
    organize_folder(DOWNLOADS_FOLDER, dry_run=DRY_RUN)
