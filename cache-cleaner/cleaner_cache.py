import argparse
from datetime import datetime, timedelta
import logging
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "cache_cleaner.log"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

USER_TAG = "Vitória"

WINDOWS_TEMP = Path.home() / "AppData" / "Local" / "Temp"
THUMBNAILS = Path.home() / "AppData" / "Local" / "Microsoft" / "Windows" / "Explorer"
RECENT_FILES = Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Recent"

BROWSER_CACHES = {
    "Chrome": Path.home() / "AppData" / "Local" / "Google" / "Chrome" / "User Data" / "Default" / "Cache",
    "Edge": Path.home() / "AppData" / "Local" / "Microsoft" / "Edge" / "User Data" / "Default" / "Cache",
    "Firefox": Path.home() / "AppData" / "Local" / "Mozilla" / "Firefox" / "Profiles",
}

THUMBNAIL_PATTERNS = ["thumbcache_*.db"]
DEFAULT_MAX_AGE_DAYS = 7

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


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024**3:
        return f"{size_bytes / 1024**2:.1f} MB"
    return f"{size_bytes / 1024**3:.2f} GB"


def _safe_delete(path: Path) -> int:
    try:
        size = path.stat().st_size
        path.unlink()
        return size
    except (OSError, PermissionError):
        return 0


def _clean_directory(folder: Path, max_age_days: int, dry_run: bool) -> tuple[int, int]:
    if not folder.exists():
        return 0, 0

    cutoff = datetime.now() - timedelta(days=max_age_days)
    count = 0
    total_bytes = 0

    for item in folder.rglob("*"):
        if not item.is_file():
            continue
        try:
            mtime = datetime.fromtimestamp(item.stat().st_mtime)
        except OSError:
            continue

        if mtime < cutoff:
            size = item.stat().st_size
            if dry_run:
                logger.info(f"[DRY RUN] {item.name} ({_format_size(size)})")
                count += 1
                total_bytes += size
            else:
                freed = _safe_delete(item)
                if freed > 0:
                    count += 1
                    total_bytes += freed

    return count, total_bytes


def clean_temp(max_age_days: int = DEFAULT_MAX_AGE_DAYS, dry_run: bool = False) -> tuple[int, int]:
    logger.info(f"Limpando %TEMP% (arquivos > {max_age_days} dias)")
    return _clean_directory(WINDOWS_TEMP, max_age_days, dry_run)


def clean_browser_caches(dry_run: bool = False) -> tuple[int, int]:
    total_count = 0
    total_bytes = 0

    for name, path in BROWSER_CACHES.items():
        if not path.exists():
            logger.info(f"[SKIP] {name}: cache não encontrado")
            continue

        logger.info(f"Limpando cache do {name}")
        if name == "Firefox":
            for profile in path.iterdir():
                cache_dir = profile / "cache2" / "entries"
                c, b = _clean_directory(cache_dir, 0, dry_run)
                total_count += c
                total_bytes += b
        else:
            c, b = _clean_directory(path, 0, dry_run)
            total_count += c
            total_bytes += b

    return total_count, total_bytes


def clean_thumbnails(dry_run: bool = False) -> tuple[int, int]:
    if not THUMBNAILS.exists():
        return 0, 0

    logger.info("Limpando thumbnails do Windows Explorer")
    count = 0
    total_bytes = 0

    for pattern in THUMBNAIL_PATTERNS:
        for item in THUMBNAILS.glob(pattern):
            size = item.stat().st_size
            if dry_run:
                logger.info(f"[DRY RUN] {item.name} ({_format_size(size)})")
                count += 1
                total_bytes += size
            else:
                freed = _safe_delete(item)
                if freed > 0:
                    count += 1
                    total_bytes += freed

    return count, total_bytes


def scan_cache_sizes() -> dict[str, int]:
    sizes: dict[str, int] = {}

    if WINDOWS_TEMP.exists():
        total = sum(f.stat().st_size for f in WINDOWS_TEMP.rglob("*") if f.is_file())
        sizes["Windows Temp"] = total

    for name, path in BROWSER_CACHES.items():
        if path.exists():
            total = 0
            if name == "Firefox":
                for profile in path.iterdir():
                    cache_dir = profile / "cache2" / "entries"
                    if cache_dir.exists():
                        total += sum(f.stat().st_size for f in cache_dir.rglob("*") if f.is_file())
            else:
                total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
            sizes[f"{name} Cache"] = total

    if THUMBNAILS.exists():
        total = sum(f.stat().st_size for f in THUMBNAILS.glob("thumbcache_*.db"))
        sizes["Thumbnails"] = total

    return sizes


def run_full_clean(
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
    scan_only: bool = False,
) -> dict[str, tuple[int, int]]:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"Iniciando limpeza de cache em {run_started} | dry_run={dry_run}")

    if scan_only:
        sizes = scan_cache_sizes()
        total = sum(sizes.values())
        logger.info("=== Scan de caches ===")
        for name, size in sorted(sizes.items(), key=lambda x: x[1], reverse=True):
            logger.info(f"  {name}: {_format_size(size)}")
        logger.info(f"  TOTAL: {_format_size(total)}")
        return {}

    results: dict[str, tuple[int, int]] = {}

    results["temp"] = clean_temp(max_age_days, dry_run)
    results["browsers"] = clean_browser_caches(dry_run)
    results["thumbnails"] = clean_thumbnails(dry_run)

    total_files = sum(r[0] for r in results.values())
    total_bytes = sum(r[1] for r in results.values())

    logger.info(
        f"Finalizado | {total_files} arquivos | {_format_size(total_bytes)} liberados | dry_run={dry_run}"
    )

    if not dry_run and (not quiet or notify) and total_files > 0:
        notify_user(
            title="Cache limpo com sucesso :3",
            message=(
                f"Oi {USER_TAG}! Limpei {total_files} arquivo(s) de cache, "
                f"liberando {_format_size(total_bytes)} bb."
            ),
            open_folder=WINDOWS_TEMP.parent,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Cache Cleaner",
            action_label="Ver log",
        )

    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Limpa caches do sistema, browsers e thumbnails.")
    parser.add_argument("--max-age-days", type=int, default=DEFAULT_MAX_AGE_DAYS,
                        help="Idade mínima em dias para limpar arquivos temp (padrão: 7).")
    parser.add_argument("--dry-run", action="store_true", help="Simula sem apagar.")
    parser.add_argument("--quiet", action="store_true", help="Suprime console.")
    parser.add_argument("--notify", action="store_true", help="Força notificação com --quiet.")
    parser.add_argument("--scan", action="store_true",
                        help="Apenas escaneia e mostra tamanho dos caches sem limpar.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    run_full_clean(
        max_age_days=args.max_age_days,
        dry_run=args.dry_run,
        quiet=args.quiet,
        notify=args.notify,
        scan_only=args.scan,
    )
