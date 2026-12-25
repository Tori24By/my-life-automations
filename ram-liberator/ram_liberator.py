"""RAM Liberator — identify and kill memory-hogging processes, flush working sets."""

import argparse
import ctypes
import logging
from datetime import datetime
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "ram_liberator.log"
REPORT_FILE = BASE_DIR / "ram_report.md"

USER_TAG = "Vitória"
DEFAULT_THRESHOLD_MB = 500

PROTECTED_PROCESSES = {
    "system", "svchost.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
    "lsass.exe", "services.exe", "smss.exe", "dwm.exe", "explorer.exe",
    "registry", "system idle process", "sihost.exe", "fontdrvhost.exe",
    "taskhostw.exe", "runtimebroker.exe", "searchhost.exe",
    "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "textinputhost.exe", "ctfmon.exe", "conhost.exe",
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


def get_memory_info() -> dict:
    try:
        import psutil
        mem = psutil.virtual_memory()
        return {
            "total": mem.total,
            "available": mem.available,
            "used": mem.used,
            "percent": mem.percent,
            "total_fmt": _format_size(mem.total),
            "available_fmt": _format_size(mem.available),
            "used_fmt": _format_size(mem.used),
        }
    except ImportError:
        return {"error": "psutil not installed"}


def list_heavy_processes(threshold_mb: int = DEFAULT_THRESHOLD_MB, top_n: int = 20) -> list[dict]:
    try:
        import psutil
    except ImportError:
        return []

    threshold_bytes = threshold_mb * 1024 * 1024
    processes = []

    for proc in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent", "status"]):
        try:
            info = proc.info
            mem = info["memory_info"]
            if mem and mem.rss >= threshold_bytes:
                processes.append({
                    "pid": info["pid"],
                    "name": info["name"],
                    "rss": mem.rss,
                    "rss_fmt": _format_size(mem.rss),
                    "cpu": info.get("cpu_percent", 0),
                    "status": info.get("status", "?"),
                    "protected": info["name"].lower() in PROTECTED_PROCESSES,
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    processes.sort(key=lambda x: x["rss"], reverse=True)
    return processes[:top_n]


def kill_process(pid: int, force: bool = False) -> dict:
    try:
        import psutil
    except ImportError:
        return {"killed": False, "error": "psutil not installed"}

    try:
        proc = psutil.Process(pid)
        name = proc.name()
        if name.lower() in PROTECTED_PROCESSES:
            return {"killed": False, "error": f"Processo protegido: {name}", "name": name}
        rss = proc.memory_info().rss
        if force:
            proc.kill()
        else:
            proc.terminate()
        logger.info(f"Encerrado: {name} (PID {pid}, {_format_size(rss)})")
        return {"killed": True, "name": name, "pid": pid, "freed": rss, "freed_fmt": _format_size(rss)}
    except psutil.NoSuchProcess:
        return {"killed": False, "error": "Processo nao encontrado"}
    except psutil.AccessDenied:
        return {"killed": False, "error": "Acesso negado (tente como admin)"}
    except Exception as e:
        return {"killed": False, "error": str(e)}


def flush_clipboard() -> bool:
    try:
        ctypes.windll.user32.OpenClipboard(0)
        ctypes.windll.user32.EmptyClipboard()
        ctypes.windll.user32.CloseClipboard()
        logger.info("Clipboard limpo")
        return True
    except Exception:
        return False


def generate_report(mem_info: dict, processes: list[dict]) -> None:
    total_proc_ram = sum(p["rss"] for p in processes)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# Relatorio de Memoria RAM\n\n")
        f.write(f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**RAM Total:** {mem_info.get('total_fmt', '?')}  \n")
        f.write(f"**RAM Usada:** {mem_info.get('used_fmt', '?')} ({mem_info.get('percent', '?')}%)  \n")
        f.write(f"**RAM Disponivel:** {mem_info.get('available_fmt', '?')}\n\n")
        f.write("## Processos Pesados\n\n")
        f.write("| # | Processo | PID | RAM | CPU% | Status |\n")
        f.write("|---|----------|-----|-----|------|--------|\n")
        for i, p in enumerate(processes, 1):
            prot = " *" if p["protected"] else ""
            f.write(f"| {i} | `{p['name']}`{prot} | {p['pid']} | {p['rss_fmt']} | {p.get('cpu', 0):.1f} | {p['status']} |\n")
        f.write(f"\n**Total consumido (top {len(processes)}):** {_format_size(total_proc_ram)}\n")
        if any(p["protected"] for p in processes):
            f.write("\n> \\* Processos protegidos do sistema (nao podem ser encerrados)\n")
    logger.info(f"Relatorio salvo em {REPORT_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser(description="RAM Liberator")
    parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD_MB, help="Threshold em MB")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--kill", type=int, nargs="+", help="PIDs para encerrar")
    parser.add_argument("--flush", action="store_true", help="Limpa clipboard")
    parser.add_argument("--report", action="store_true", help="Gera relatorio markdown.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args()

    setup_logging(args.quiet)
    logger.info("=== RAM Liberator ===")

    mem_info = get_memory_info()
    logger.info(f"RAM: {mem_info.get('used_fmt', '?')} / {mem_info.get('total_fmt', '?')} ({mem_info.get('percent', '?')}%)")

    if args.kill:
        for pid in args.kill:
            result = kill_process(pid)
            if result["killed"]:
                logger.info(f"  Encerrado: {result['name']} ({result['freed_fmt']})")
            else:
                logger.warning(f"  Falha PID {pid}: {result.get('error', '?')}")
    elif args.flush:
        flush_clipboard()
    else:
        processes = list_heavy_processes(args.threshold, args.top)
        for p in processes:
            prot = " [PROTEGIDO]" if p["protected"] else ""
            logger.info(f"  {p['rss_fmt']:>10}  {p['name']} (PID {p['pid']}){prot}")

        if args.report:
            generate_report(mem_info, processes)

    if args.notify:
        notify_user(
            title=f"{USER_TAG} - RAM Liberator",
            msg=f"RAM: {mem_info.get('percent', '?')}% em uso ({mem_info.get('available_fmt', '?')} livre)",
        )


if __name__ == "__main__":
    main()
