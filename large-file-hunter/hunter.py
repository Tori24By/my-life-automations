"""Large File Hunter — find and manage the biggest files on disk."""

import argparse
import csv
import logging
from datetime import datetime
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "hunter.log"
REPORT_FILE = BASE_DIR / "hunter_report.md"
HISTORY_FILE = BASE_DIR / "scan_history.csv"

USER_TAG = "Vitória"
DEFAULT_TARGET = Path.home() / "Downloads"
DEFAULT_TOP_N = 20
DEFAULT_MIN_SIZE_MB = 50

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


def scan_large_files(
    target: Path,
    min_size_mb: int = DEFAULT_MIN_SIZE_MB,
    top_n: int = DEFAULT_TOP_N,
) -> list[dict]:
    min_bytes = min_size_mb * 1024 * 1024
    results = []

    logger.info(f"Varrendo {target} (min: {min_size_mb} MB)")
    for item in target.rglob("*"):
        if not item.is_file():
            continue
        try:
            size = item.stat().st_size
            if size >= min_bytes:
                results.append({
                    "path": str(item),
                    "name": item.name,
                    "size": size,
                    "size_fmt": _format_size(size),
                    "ext": item.suffix.lower(),
                    "modified": datetime.fromtimestamp(item.stat().st_mtime).isoformat(timespec="seconds"),
                })
        except (OSError, PermissionError):
            continue

    results.sort(key=lambda x: x["size"], reverse=True)
    return results[:top_n]


def folder_usage(target: Path, depth: int = 1) -> list[dict]:
    usage = {}
    for item in target.rglob("*"):
        if not item.is_file():
            continue
        try:
            rel = item.relative_to(target)
            parts = rel.parts[:depth]
            key = str(Path(*parts)) if parts else "."
            usage[key] = usage.get(key, 0) + item.stat().st_size
        except (OSError, PermissionError, ValueError):
            continue

    result = [{"folder": k, "size": v, "size_fmt": _format_size(v)} for k, v in usage.items()]
    result.sort(key=lambda x: x["size"], reverse=True)
    return result[:20]


def move_file(filepath: str, dest_dir: Path) -> bool:
    src = Path(filepath)
    if not src.exists():
        logger.warning(f"Arquivo nao encontrado: {filepath}")
        return False
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    counter = 1
    while dest.exists():
        dest = dest_dir / f"{src.stem}_{counter}{src.suffix}"
        counter += 1
    try:
        src.rename(dest)
        logger.info(f"Movido: {src.name} -> {dest}")
        return True
    except (OSError, PermissionError) as e:
        logger.error(f"Erro ao mover {src.name}: {e}")
        return False


def delete_file(filepath: str) -> tuple[bool, int]:
    src = Path(filepath)
    if not src.exists():
        return False, 0
    try:
        size = src.stat().st_size
        src.unlink()
        logger.info(f"Deletado: {src.name} ({_format_size(size)})")
        return True, size
    except (OSError, PermissionError) as e:
        logger.error(f"Erro ao deletar {src.name}: {e}")
        return False, 0


def generate_report(files: list[dict], folders: list[dict], target: Path) -> None:
    total = sum(f["size"] for f in files)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# Relatorio de Arquivos Grandes\n\n")
        f.write(f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**Pasta:** `{target}`  \n")
        f.write(f"**Arquivos encontrados:** {len(files)}  \n")
        f.write(f"**Total ocupado:** {_format_size(total)}\n\n")
        f.write("## Maiores Arquivos\n\n")
        f.write("| # | Arquivo | Tamanho | Extensao | Modificado |\n")
        f.write("|---|---------|---------|----------|------------|\n")
        for i, fi in enumerate(files, 1):
            f.write(f"| {i} | `{fi['name']}` | {fi['size_fmt']} | {fi['ext']} | {fi['modified'][:10]} |\n")
        f.write("\n## Uso por Pasta\n\n")
        f.write("| Pasta | Tamanho |\n")
        f.write("|-------|---------|\n")
        for fo in folders:
            f.write(f"| `{fo['folder']}` | {fo['size_fmt']} |\n")
    logger.info(f"Relatorio salvo em {REPORT_FILE}")


def save_history(files: list[dict], target: Path) -> None:
    is_new = not HISTORY_FILE.exists()
    with open(HISTORY_FILE, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["timestamp", "target", "file_count", "total_bytes"])
        total = sum(fi["size"] for fi in files)
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            str(target),
            len(files),
            total,
        ])


def main() -> None:
    parser = argparse.ArgumentParser(description="Large File Hunter")
    parser.add_argument("--target", type=str, default=str(DEFAULT_TARGET))
    parser.add_argument("--min-size", type=int, default=DEFAULT_MIN_SIZE_MB, help="Tamanho minimo em MB")
    parser.add_argument("--top", type=int, default=DEFAULT_TOP_N)
    parser.add_argument("--report", action="store_true", help="Gera relatorio markdown.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args()

    setup_logging(args.quiet)
    target = Path(args.target)

    files = scan_large_files(target, args.min_size, args.top)
    folders = folder_usage(target)

    total = sum(f["size"] for f in files)
    logger.info(f"Encontrados {len(files)} arquivos >= {args.min_size} MB ({_format_size(total)} total)")

    for f in files:
        logger.info(f"  {f['size_fmt']:>10}  {f['name']}")

    if args.report:
        generate_report(files, folders, target)

    save_history(files, target)

    if args.notify:
        notify_user(
            title=f"{USER_TAG} - Large File Hunter",
            msg=f"Encontrados {len(files)} arquivos grandes ({_format_size(total)})",
        )


if __name__ == "__main__":
    main()
