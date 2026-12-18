from pathlib import Path
import shutil
import tkinter as tk
from tkinter import messagebox

try:
    from winotify import Notification
    HAS_WINOTIFY = True
except ImportError:
    HAS_WINOTIFY = False

DOWNLOADS_FOLDER = Path.home() / "Downloads"
DRY_RUN = True  # Mude para False quando quiser mover arquivos de verdade
NOTIFY_ON_EMPTY = False  # Mude para True se quiser aviso mesmo com 0 arquivos movidos

CATEGORIES = {
    "Docs": [".pdf", ".docx", ".doc", ".xlsx", ".pptx", ".txt", ".md"],
    "Images": [".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"],
    "Archives": [".zip", ".rar", ".7z"],
    "Installers": [".exe", ".msi"],
    "Code": [".py", ".java", ".sql", ".html", ".css", ".js", ".json"],
}

TEMP_EXTENSIONS = {".crdownload", ".part", ".tmp"}


def get_category(extension: str) -> str:
    extension = extension.lower()
    for folder_name, extensions in CATEGORIES.items():
        if extension in extensions:
            return folder_name
    return "Others"


def get_unique_path(destination: Path) -> Path:
    """Se já existir um arquivo com o mesmo nome, adiciona _1, _2, etc."""
    if not destination.exists():
        return destination

    counter = 1
    while True:
        new_name = f"{destination.stem}_{counter}{destination.suffix}"
        candidate = destination.parent / new_name
        if not candidate.exists():
            return candidate
        counter += 1


def notify_user(title: str, message: str) -> None:
    """Exibe toast nativo no Windows; se falhar ou não existir, usa janela Tkinter."""
    if HAS_WINOTIFY:
        try:
            toast = Notification(
                app_id="Organizador de Downloads",
                title=title,
                msg=message,
            )
            toast.show()
            return
        except Exception:
            pass

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    messagebox.showinfo(title, message)
    root.destroy()


def organize_folder(folder: Path, dry_run: bool = True) -> int:
    if not folder.exists():
        print(f"Pasta não encontrada: {folder}")
        return 0

    moved_count = 0
    error_count = 0

    for item in folder.iterdir():
        if not item.is_file():
            continue

        suffix = item.suffix.lower()

        # Ignora arquivos do sistema, temporários do Office e downloads em andamento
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
            print(f"[DRY RUN] {item.name}  ->  {category}/{target_path.name}")
            moved_count += 1
            continue

        try:
            target_folder.mkdir(exist_ok=True)
            shutil.move(str(item), str(target_path))
            print(f"[MOVED] {item.name}  ->  {category}/{target_path.name}")
            moved_count += 1
        except OSError as exc:
            error_count += 1
            print(f"[ERROR] {item.name}: {exc}")

    print(f"\nConcluído! Arquivos processados: {moved_count} | Erros: {error_count}")

    if not dry_run and (moved_count > 0 or NOTIFY_ON_EMPTY):
        msg = (
            f"{moved_count} arquivo(s) movido(s) para as subpastas."
            if error_count == 0
            else f"{moved_count} movido(s), {error_count} com erro (verifique o log)."
        )
        notify_user("Downloads organizados", msg)

    return moved_count


if __name__ == "__main__":
    organize_folder(DOWNLOADS_FOLDER, dry_run=DRY_RUN)
