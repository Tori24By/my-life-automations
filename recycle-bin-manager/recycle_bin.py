"""Recycle Bin Manager — view, analyze and empty the Windows recycle bin."""

import argparse
import ctypes
import logging
from datetime import datetime
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "recycle_bin.log"
REPORT_FILE = BASE_DIR / "recycle_bin_report.md"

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


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024**3:
        return f"{size_bytes / 1024**2:.1f} MB"
    return f"{size_bytes / 1024**3:.2f} GB"


def get_recycle_bin_info() -> dict:
    """Get recycle bin size and item count using PowerShell."""
    try:
        ps_cmd = (
            "$shell = New-Object -ComObject Shell.Application; "
            "$bin = $shell.Namespace(10); "
            "$items = $bin.Items(); "
            "$count = $items.Count; "
            "$size = 0; "
            "$details = @(); "
            "foreach($i in $items){ "
            "  try { $s = (Get-Item $i.Path -ErrorAction SilentlyContinue).Length; $size += $s; "
            "    $details += [PSCustomObject]@{Name=$i.Name;Size=$s;Type=$i.Type} } "
            "  catch { $details += [PSCustomObject]@{Name=$i.Name;Size=0;Type=$i.Type} } "
            "}; "
            "Write-Output \"COUNT:$count\"; "
            "Write-Output \"SIZE:$size\"; "
            "foreach($d in $details){ Write-Output \"ITEM:$($d.Name)|$($d.Size)|$($d.Type)\" }"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True, text=True, timeout=30,
        )
        output = result.stdout.strip()
        count = 0
        size = 0
        items = []

        for line in output.split("\n"):
            line = line.strip()
            if line.startswith("COUNT:"):
                count = int(line.split(":")[1])
            elif line.startswith("SIZE:"):
                size = int(line.split(":")[1])
            elif line.startswith("ITEM:"):
                parts = line[5:].split("|")
                if len(parts) >= 3:
                    items.append({
                        "name": parts[0],
                        "size": int(parts[1]) if parts[1].isdigit() else 0,
                        "type": parts[2],
                    })

        items.sort(key=lambda x: x["size"], reverse=True)
        return {
            "count": count,
            "size": size,
            "size_fmt": _format_size(size),
            "items": items[:30],
        }
    except Exception as e:
        logger.error(f"Erro ao acessar lixeira: {e}")
        return {"count": 0, "size": 0, "size_fmt": "0 B", "items": [], "error": str(e)}


def empty_recycle_bin(dry_run: bool = False) -> dict:
    info = get_recycle_bin_info()
    if info["count"] == 0:
        logger.info("Lixeira ja esta vazia.")
        return {"emptied": False, "reason": "already_empty", **info}

    if dry_run:
        logger.info(f"[DRY RUN] Lixeira: {info['count']} itens, {info['size_fmt']}")
        return {"emptied": False, "reason": "dry_run", **info}

    try:
        SHEmptyRecycleBin = ctypes.windll.shell32.SHEmptyRecycleBinW
        SHERB_NOCONFIRMATION = 0x00000001
        SHERB_NOPROGRESSUI = 0x00000002
        SHERB_NOSOUND = 0x00000004
        flags = SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
        SHEmptyRecycleBin(None, None, flags)
        logger.info(f"Lixeira esvaziada: {info['count']} itens, {info['size_fmt']} liberados")
        return {"emptied": True, **info}
    except Exception as e:
        logger.error(f"Erro ao esvaziar lixeira: {e}")
        return {"emptied": False, "reason": str(e), **info}


def generate_report(info: dict) -> None:
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# Relatorio da Lixeira\n\n")
        f.write(f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**Itens:** {info['count']}  \n")
        f.write(f"**Tamanho total:** {info['size_fmt']}\n\n")
        if info["items"]:
            f.write("## Maiores Itens na Lixeira\n\n")
            f.write("| # | Arquivo | Tamanho | Tipo |\n")
            f.write("|---|---------|---------|------|\n")
            for i, item in enumerate(info["items"][:20], 1):
                f.write(f"| {i} | `{item['name']}` | {_format_size(item['size'])} | {item['type']} |\n")
        else:
            f.write("Lixeira vazia.\n")
    logger.info(f"Relatorio salvo em {REPORT_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Recycle Bin Manager")
    parser.add_argument("--scan", action="store_true", help="Mostra conteudo da lixeira.")
    parser.add_argument("--empty", action="store_true", help="Esvazia a lixeira.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatorio markdown.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args()

    setup_logging(args.quiet)
    logger.info("=== Recycle Bin Manager ===")

    if args.empty:
        result = empty_recycle_bin(dry_run=args.dry_run)
        if args.notify and result.get("emptied"):
            notify_user(
                title=f"{USER_TAG} - Recycle Bin Manager",
                msg=f"Lixeira esvaziada: {result['size_fmt']} liberados",
            )
    else:
        info = get_recycle_bin_info()
        logger.info(f"Lixeira: {info['count']} itens, {info['size_fmt']}")
        for item in info["items"][:10]:
            logger.info(f"  {_format_size(item['size']):>10}  {item['name']}")
        if args.report:
            generate_report(info)
        if args.notify:
            notify_user(
                title=f"{USER_TAG} - Recycle Bin Manager",
                msg=f"Lixeira: {info['count']} itens ({info['size_fmt']})",
            )


if __name__ == "__main__":
    main()
