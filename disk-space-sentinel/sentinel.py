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
LOG_FILE = BASE_DIR / "sentinel.log"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

DEFAULT_DRIVE = Path("C:/")
DEFAULT_SCAN_FOLDER = Path.home() / "Downloads"
DEFAULT_MIN_FREE_PCT = 15.0
DEFAULT_TOP_N = 5
USER_TAG = "Vitória"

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


def get_disk_stats(drive_path: Path) -> dict[str, float]:
    usage = shutil.disk_usage(drive_path)
    total_gb = usage.total / (1024**3)
    free_gb = usage.free / (1024**3)
    used_gb = usage.used / (1024**3)
    free_pct = (usage.free / usage.total) * 100 if usage.total else 0.0
    return {
        "total_gb": round(total_gb, 2),
        "used_gb": round(used_gb, 2),
        "free_gb": round(free_gb, 2),
        "free_pct": round(free_pct, 2),
    }


def get_top_subfolders(folder: Path, top_n: int = DEFAULT_TOP_N) -> list[tuple[Path, float]]:
    if not folder.exists() or not folder.is_dir():
        return []

    sizes: list[tuple[Path, float]] = []
    for child in folder.iterdir():
        if not child.is_dir():
            continue
        total_bytes = 0
        for file_path in child.rglob("*"):
            if file_path.is_file():
                try:
                    total_bytes += file_path.stat().st_size
                except OSError:
                    continue
        sizes.append((child, round(total_bytes / (1024**2), 2)))

    sizes.sort(key=lambda pair: pair[1], reverse=True)
    return sizes[:top_n]


def build_alert_message(stats: dict[str, float], top_folders: list[tuple[Path, float]]) -> tuple[str, str]:
    top_text = ", ".join(f"{p.name} ({mb} MB)" for p, mb in top_folders[:3]) or "sem subpastas"
    title = f"Alerta de disco: {stats['free_pct']}% livre :3"
    msg = (
        f"Oi {USER_TAG}! Restam {stats['free_gb']} GB livres em disco. "
        f"Maiores pastas: {top_text}."
    )
    return title, msg


def run_sentinel(
    drive: Path = DEFAULT_DRIVE,
    scan_folder: Path = DEFAULT_SCAN_FOLDER,
    min_free_pct: float = DEFAULT_MIN_FREE_PCT,
    top_n: int = DEFAULT_TOP_N,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
) -> bool:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stats = get_disk_stats(drive)
    top_folders = get_top_subfolders(scan_folder, top_n=top_n)

    logger.info(
        f"Check disco em {run_started} | drive={drive} | free={stats['free_gb']}GB "
        f"({stats['free_pct']}%) | threshold={min_free_pct}% | dry_run={dry_run}"
    )
    for folder_path, size_mb in top_folders:
        logger.info(f"[TOP] {folder_path.name}: {size_mb} MB")

    is_alert = stats["free_pct"] < min_free_pct
    should_notify = is_alert and (not dry_run) and (not quiet or notify)

    if should_notify:
        title, msg = build_alert_message(stats, top_folders)
        notify_user(
            title=title,
            message=msg,
            open_folder=scan_folder if scan_folder.exists() else drive,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Disk Space Sentinel",
            action_label="Abrir pasta",
        )

    return is_alert


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monitora espaço em disco e top pastas.")
    parser.add_argument("--drive", type=Path, default=DEFAULT_DRIVE)
    parser.add_argument("--scan-folder", type=Path, default=DEFAULT_SCAN_FOLDER)
    parser.add_argument("--min-free-pct", type=float, default=DEFAULT_MIN_FREE_PCT)
    parser.add_argument("--top-n", type=int, default=DEFAULT_TOP_N)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    run_sentinel(
        drive=args.drive,
        scan_folder=args.scan_folder.expanduser().resolve(),
        min_free_pct=args.min_free_pct,
        top_n=args.top_n,
        dry_run=args.dry_run,
        quiet=args.quiet,
        notify=args.notify,
    )
