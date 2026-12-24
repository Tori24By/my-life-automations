import argparse
import csv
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
HISTORY_FILE = BASE_DIR / "disk_history.csv"

DEFAULT_DRIVE = Path("C:/")
DEFAULT_SCAN_FOLDER = Path.home() / "Downloads"
DEFAULT_MIN_FREE_PCT = 15.0
DEFAULT_TOP_N = 5
DEFAULT_TOP_FILES = 10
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


def get_top_files(folder: Path, top_n: int = DEFAULT_TOP_FILES) -> list[tuple[Path, int]]:
    if not folder.exists() or not folder.is_dir():
        return []

    files: list[tuple[Path, int]] = []
    for file_path in folder.rglob("*"):
        if file_path.is_file():
            try:
                files.append((file_path, file_path.stat().st_size))
            except OSError:
                continue

    files.sort(key=lambda pair: pair[1], reverse=True)
    return files[:top_n]


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024**3:
        return f"{size_bytes / 1024**2:.1f} MB"
    return f"{size_bytes / 1024**3:.2f} GB"


def save_history(stats: dict[str, float]) -> None:
    is_new = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["timestamp", "total_gb", "used_gb", "free_gb", "free_pct"])
        writer.writerow([
            datetime.now().isoformat(),
            stats["total_gb"],
            stats["used_gb"],
            stats["free_gb"],
            stats["free_pct"],
        ])


def show_history(last_n: int = 10) -> list[dict]:
    if not HISTORY_FILE.exists():
        logger.info("Nenhum histórico encontrado ainda.")
        return []

    rows: list[dict] = []
    with HISTORY_FILE.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    recent = rows[-last_n:]
    logger.info(f"Últimas {len(recent)} leituras de disco:")
    for r in recent:
        logger.info(f"  {r['timestamp'][:19]} | {r['free_gb']} GB livres ({r['free_pct']}%)")

    if len(recent) >= 2:
        first_free = float(recent[0]["free_pct"])
        last_free = float(recent[-1]["free_pct"])
        delta = last_free - first_free
        trend = "subindo" if delta > 0 else "caindo" if delta < 0 else "estável"
        logger.info(f"  Tendência: espaço livre {trend} ({delta:+.1f}% desde {recent[0]['timestamp'][:10]})")

    return recent


def build_alert_message(
    stats: dict[str, float],
    top_folders: list[tuple[Path, float]],
    top_files: list[tuple[Path, int]],
) -> tuple[str, str]:
    top_folder_text = ", ".join(f"{p.name} ({mb} MB)" for p, mb in top_folders[:3]) or "sem subpastas"
    top_file_text = ", ".join(f"{p.name} ({_format_size(s)})" for p, s in top_files[:3]) or "nenhum"
    title = f"Alerta de disco: {stats['free_pct']}% livre :3"
    msg = (
        f"Oi {USER_TAG}! Restam {stats['free_gb']} GB livres em disco. "
        f"Maiores pastas: {top_folder_text}. "
        f"Maiores arquivos: {top_file_text}."
    )
    return title, msg


def run_sentinel(
    drive: Path = DEFAULT_DRIVE,
    scan_folder: Path = DEFAULT_SCAN_FOLDER,
    min_free_pct: float = DEFAULT_MIN_FREE_PCT,
    top_n: int = DEFAULT_TOP_N,
    top_files_n: int = DEFAULT_TOP_FILES,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
) -> bool:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stats = get_disk_stats(drive)
    top_folders = get_top_subfolders(scan_folder, top_n=top_n)
    top_files = get_top_files(scan_folder, top_n=top_files_n)

    if not dry_run:
        save_history(stats)

    logger.info(
        f"Check disco em {run_started} | drive={drive} | free={stats['free_gb']}GB "
        f"({stats['free_pct']}%) | threshold={min_free_pct}% | dry_run={dry_run}"
    )
    for folder_path, size_mb in top_folders:
        logger.info(f"[TOP FOLDER] {folder_path.name}: {size_mb} MB")
    for file_path, size_bytes in top_files[:5]:
        logger.info(f"[TOP FILE] {file_path.name}: {_format_size(size_bytes)}")

    is_alert = stats["free_pct"] < min_free_pct
    should_notify = is_alert and (not dry_run) and (not quiet or notify)

    if should_notify:
        title, msg = build_alert_message(stats, top_folders, top_files)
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
    parser = argparse.ArgumentParser(description="Monitora espaço em disco e top pastas/arquivos.")
    parser.add_argument("--drive", type=Path, default=DEFAULT_DRIVE)
    parser.add_argument("--scan-folder", type=Path, default=DEFAULT_SCAN_FOLDER)
    parser.add_argument("--min-free-pct", type=float, default=DEFAULT_MIN_FREE_PCT)
    parser.add_argument("--top-n", type=int, default=DEFAULT_TOP_N, help="Top N pastas.")
    parser.add_argument("--top-files", type=int, default=DEFAULT_TOP_FILES, help="Top N maiores arquivos.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--history", type=int, nargs="?", const=10, default=None,
                        help="Exibe as últimas N leituras de disco (padrão: 10).")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)

    if args.history is not None:
        show_history(last_n=args.history)
    else:
        run_sentinel(
            drive=args.drive,
            scan_folder=args.scan_folder.expanduser().resolve(),
            min_free_pct=args.min_free_pct,
            top_n=args.top_n,
            top_files_n=args.top_files,
            dry_run=args.dry_run,
            quiet=args.quiet,
            notify=args.notify,
        )
