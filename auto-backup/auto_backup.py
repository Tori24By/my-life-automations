import argparse
from datetime import datetime
import hashlib
import logging
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "auto_backup.log"
REPORT_FILE = BASE_DIR / "backup_report.md"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

USER_TAG = "Vitória"

DEFAULT_SOURCES = [
    Path.home() / "Documents",
    Path.home() / "Desktop",
]
DEFAULT_DEST = Path.home() / "Backups"

IGNORE_PATTERNS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".env"}
IGNORE_EXTENSIONS = {".tmp", ".crdownload", ".part"}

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


def _file_hash(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def _should_ignore(path: Path) -> bool:
    for part in path.parts:
        if part in IGNORE_PATTERNS:
            return True
    return path.suffix.lower() in IGNORE_EXTENSIONS


def _needs_backup(src: Path, dst: Path) -> bool:
    if not dst.exists():
        return True
    try:
        return src.stat().st_mtime > dst.stat().st_mtime
    except OSError:
        return True


def backup_folder(
    source: Path,
    dest: Path,
    dry_run: bool = False,
) -> tuple[int, int, int]:
    if not source.exists():
        logger.warning(f"Pasta fonte não encontrada: {source}")
        return 0, 0, 0

    copied = 0
    skipped = 0
    total_bytes = 0

    for item in source.rglob("*"):
        if not item.is_file() or _should_ignore(item):
            continue

        relative = item.relative_to(source)
        target = dest / relative

        if not _needs_backup(item, target):
            skipped += 1
            continue

        if dry_run:
            logger.info(f"[DRY RUN] {relative}")
            copied += 1
            total_bytes += item.stat().st_size
            continue

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(item), str(target))
            copied += 1
            total_bytes += item.stat().st_size
        except OSError as exc:
            logger.error(f"[ERROR] {relative}: {exc}")

    return copied, skipped, total_bytes


def run_backup(
    sources: list[Path] | None = None,
    dest: Path = DEFAULT_DEST,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
    report: bool = False,
) -> dict:
    if sources is None:
        sources = DEFAULT_SOURCES

    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_root = dest / f"backup_{timestamp}"

    logger.info(f"Iniciando backup em {run_started} | destino={backup_root} | dry_run={dry_run}")

    results: dict[str, tuple[int, int, int]] = {}
    total_copied = 0
    total_bytes = 0

    for source in sources:
        source = source.expanduser().resolve()
        target = backup_root / source.name
        logger.info(f"Backup de {source.name}...")
        copied, skipped, bytes_copied = backup_folder(source, target, dry_run)
        results[source.name] = (copied, skipped, bytes_copied)
        total_copied += copied
        total_bytes += bytes_copied
        logger.info(f"  {source.name}: {copied} copiados, {skipped} pulados, {_format_size(bytes_copied)}")

    logger.info(f"Finalizado | {total_copied} arquivos | {_format_size(total_bytes)} | dry_run={dry_run}")

    if report:
        _generate_report(run_started, backup_root, results, total_copied, total_bytes)

    if total_copied > 0 and not dry_run and (not quiet or notify):
        notify_user(
            title="Backup concluído :3",
            message=f"Oi {USER_TAG}! Backup de {total_copied} arquivo(s) ({_format_size(total_bytes)}) feito com sucesso bb.",
            open_folder=backup_root if backup_root.exists() else dest,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Auto Backup",
            action_label="Abrir backup",
        )

    return {"results": results, "total_copied": total_copied, "total_bytes": total_bytes}


def _generate_report(
    run_started: str,
    backup_root: Path,
    results: dict,
    total_copied: int,
    total_bytes: int,
) -> None:
    lines = [
        "# Relatório de Backup",
        "",
        f"**Data:** {run_started}  ",
        f"**Destino:** `{backup_root}`  ",
        f"**Total copiado:** {total_copied} arquivos ({_format_size(total_bytes)})  ",
        "",
        "## Por pasta",
        "",
        "| Pasta | Copiados | Pulados | Tamanho |",
        "|---|---|---|---|",
    ]

    for name, (copied, skipped, bytes_copied) in results.items():
        lines.append(f"| {name} | {copied} | {skipped} | {_format_size(bytes_copied)} |")

    lines.append("")
    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"Relatório gerado em {REPORT_FILE}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backup incremental de pastas importantes.")
    parser.add_argument("--sources", nargs="+", type=Path, default=None,
                        help="Pastas a fazer backup (padrão: Documents, Desktop).")
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST,
                        help="Pasta destino dos backups.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatório markdown.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    run_backup(
        sources=args.sources,
        dest=args.dest.expanduser().resolve(),
        dry_run=args.dry_run,
        quiet=args.quiet,
        notify=args.notify,
        report=args.report,
    )
