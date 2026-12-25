"""Windows Update Cleaner — clean update caches, delivery optimization and old logs."""

import argparse
import logging
from datetime import datetime, timedelta
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "update_cleaner.log"
REPORT_FILE = BASE_DIR / "update_cleaner_report.md"

USER_TAG = "Vitória"

CLEANUP_TARGETS = {
    "Windows Update Cache": Path("C:/Windows/SoftwareDistribution/Download"),
    "Delivery Optimization": Path.home() / "AppData" / "Local" / "Microsoft" / "Windows" / "DeliveryOptimization" / "Cache",
    "Windows Temp": Path("C:/Windows/Temp"),
    "Prefetch": Path("C:/Windows/Prefetch"),
    "Windows Logs": Path("C:/Windows/Logs"),
    "Installer Patches": Path("C:/Windows/Installer/$PatchCache$"),
}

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


def scan_target(path: Path, max_age_days: int = 0) -> dict:
    if not path.exists():
        return {"path": str(path), "exists": False, "count": 0, "size": 0}

    cutoff = datetime.now() - timedelta(days=max_age_days) if max_age_days > 0 else None
    count = 0
    total = 0

    for item in path.rglob("*"):
        if not item.is_file():
            continue
        try:
            stat = item.stat()
            if cutoff:
                mtime = datetime.fromtimestamp(stat.st_mtime)
                if mtime > cutoff:
                    continue
            count += 1
            total += stat.st_size
        except (OSError, PermissionError):
            continue

    return {"path": str(path), "exists": True, "count": count, "size": total, "size_fmt": _format_size(total)}


def clean_target(path: Path, max_age_days: int = 0, dry_run: bool = False) -> tuple[int, int]:
    if not path.exists():
        return 0, 0

    cutoff = datetime.now() - timedelta(days=max_age_days) if max_age_days > 0 else None
    count = 0
    total = 0

    for item in path.rglob("*"):
        if not item.is_file():
            continue
        try:
            stat = item.stat()
            if cutoff:
                mtime = datetime.fromtimestamp(stat.st_mtime)
                if mtime > cutoff:
                    continue
            size = stat.st_size
            if dry_run:
                logger.info(f"[DRY RUN] {item.name} ({_format_size(size)})")
            else:
                item.unlink()
                logger.info(f"Deletado: {item.name} ({_format_size(size)})")
            count += 1
            total += size
        except (OSError, PermissionError):
            continue

    return count, total


def scan_all() -> list[dict]:
    results = []
    for name, path in CLEANUP_TARGETS.items():
        info = scan_target(path)
        info["name"] = name
        results.append(info)
        if info["exists"]:
            logger.info(f"  {name}: {info.get('size_fmt', '0 B')} ({info['count']} arquivos)")
        else:
            logger.info(f"  {name}: pasta nao encontrada")
    return results


def clean_all(dry_run: bool = False) -> list[dict]:
    results = []
    for name, path in CLEANUP_TARGETS.items():
        c, s = clean_target(path, dry_run=dry_run)
        results.append({"name": name, "count": c, "size": s, "size_fmt": _format_size(s)})
        logger.info(f"  {name}: {c} arquivos {'(dry run)' if dry_run else 'removidos'} ({_format_size(s)})")
    return results


def generate_report(scan_results: list[dict]) -> None:
    total = sum(r["size"] for r in scan_results)
    total_count = sum(r["count"] for r in scan_results)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# Relatorio de Limpeza do Windows\n\n")
        f.write(f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**Total recuperavel:** {_format_size(total)}  \n")
        f.write(f"**Arquivos:** {total_count}\n\n")
        f.write("## Detalhes por Categoria\n\n")
        f.write("| Categoria | Arquivos | Tamanho | Status |\n")
        f.write("|-----------|----------|---------|--------|\n")
        for r in scan_results:
            status = "encontrado" if r.get("exists", True) else "nao encontrado"
            f.write(f"| {r.get('name', r['path'])} | {r['count']} | {r.get('size_fmt', _format_size(r['size']))} | {status} |\n")
    logger.info(f"Relatorio salvo em {REPORT_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Windows Update Cleaner")
    parser.add_argument("--scan", action="store_true", help="Apenas escaneia sem limpar.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatorio markdown.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args()

    setup_logging(args.quiet)
    logger.info("=== Windows Update Cleaner ===")

    if args.scan or args.report:
        results = scan_all()
        total = sum(r["size"] for r in results)
        logger.info(f"Total recuperavel: {_format_size(total)}")
        if args.report:
            generate_report(results)
    else:
        results = clean_all(dry_run=args.dry_run)
        total = sum(r["size"] for r in results)
        total_count = sum(r["count"] for r in results)
        prefix = "[DRY RUN] " if args.dry_run else ""
        logger.info(f"{prefix}Total: {total_count} arquivos, {_format_size(total)} liberados")

    if args.notify:
        total = sum(r["size"] for r in results)
        notify_user(
            title=f"{USER_TAG} - Windows Update Cleaner",
            msg=f"Limpeza concluida: {_format_size(total)} liberados",
        )


if __name__ == "__main__":
    main()
