"""Browser Memory Guard — monitor browser memory usage, restart preserving tabs."""

import argparse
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
LOG_FILE = BASE_DIR / "browser_guard.log"
REPORT_FILE = BASE_DIR / "browser_report.md"

USER_TAG = "Vitória"
DEFAULT_THRESHOLD_MB = 2000

BROWSERS = {
    "chrome": {"process": "chrome.exe", "name": "Google Chrome", "exe": "chrome"},
    "msedge": {"process": "msedge.exe", "name": "Microsoft Edge", "exe": "msedge"},
    "firefox": {"process": "firefox.exe", "name": "Firefox", "exe": "firefox"},
    "brave": {"process": "brave.exe", "name": "Brave", "exe": "brave"},
    "opera": {"process": "opera.exe", "name": "Opera", "exe": "opera"},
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


def get_browser_stats() -> list[dict]:
    try:
        import psutil
    except ImportError:
        return []

    browser_data = {}

    for proc in psutil.process_iter(["pid", "name", "memory_info", "cpu_percent"]):
        try:
            info = proc.info
            pname = info["name"].lower() if info["name"] else ""
            for key, binfo in BROWSERS.items():
                if pname == binfo["process"].lower():
                    if key not in browser_data:
                        browser_data[key] = {
                            "key": key,
                            "name": binfo["name"],
                            "process": binfo["process"],
                            "processes": 0,
                            "total_rss": 0,
                            "total_cpu": 0,
                            "pids": [],
                        }
                    mem = info["memory_info"]
                    browser_data[key]["processes"] += 1
                    browser_data[key]["total_rss"] += mem.rss if mem else 0
                    browser_data[key]["total_cpu"] += info.get("cpu_percent", 0) or 0
                    browser_data[key]["pids"].append(info["pid"])
                    break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    results = []
    for key, data in browser_data.items():
        data["total_rss_fmt"] = _format_size(data["total_rss"])
        data["estimated_tabs"] = max(1, data["processes"] - 1)
        results.append(data)

    results.sort(key=lambda x: x["total_rss"], reverse=True)
    return results


def kill_browser(browser_key: str, dry_run: bool = False) -> dict:
    stats = get_browser_stats()
    browser = None
    for s in stats:
        if s["key"] == browser_key:
            browser = s
            break

    if not browser:
        return {"killed": False, "error": f"Browser {browser_key} nao esta rodando"}

    if dry_run:
        logger.info(f"[DRY RUN] Encerraria {browser['name']}: {browser['processes']} processos, {browser['total_rss_fmt']}")
        return {"killed": False, "reason": "dry_run", **browser}

    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", browser["process"]],
            capture_output=True, timeout=15,
        )
        logger.info(f"Encerrado: {browser['name']} ({browser['processes']} processos, {browser['total_rss_fmt']})")
        return {"killed": True, **browser}
    except Exception as e:
        return {"killed": False, "error": str(e)}


def restart_browser(browser_key: str) -> dict:
    result = kill_browser(browser_key)
    if not result.get("killed"):
        return result

    binfo = BROWSERS.get(browser_key)
    if not binfo:
        return {"restarted": False, "error": "Browser desconhecido"}

    try:
        import time
        time.sleep(2)
        subprocess.Popen(
            [binfo["exe"], "--restore-last-session"],
            shell=True,
        )
        logger.info(f"Reiniciado: {binfo['name']} (com restauracao de abas)")
        return {"restarted": True, **result}
    except Exception as e:
        return {"restarted": False, "error": str(e), **result}


def generate_report(stats: list[dict]) -> None:
    total_ram = sum(s["total_rss"] for s in stats)
    total_procs = sum(s["processes"] for s in stats)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# Relatorio de Memoria dos Browsers\n\n")
        f.write(f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**Browsers ativos:** {len(stats)}  \n")
        f.write(f"**RAM total browsers:** {_format_size(total_ram)}  \n")
        f.write(f"**Processos totais:** {total_procs}\n\n")
        f.write("## Consumo por Browser\n\n")
        f.write("| Browser | Processos | Tabs (est.) | RAM | CPU% |\n")
        f.write("|---------|-----------|-------------|-----|------|\n")
        for s in stats:
            f.write(f"| {s['name']} | {s['processes']} | ~{s['estimated_tabs']} | {s['total_rss_fmt']} | {s['total_cpu']:.1f} |\n")
        if stats:
            top = stats[0]
            f.write(f"\n> **Maior consumidor:** {top['name']} com {top['total_rss_fmt']} em ~{top['estimated_tabs']} tabs\n")
    logger.info(f"Relatorio salvo em {REPORT_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Browser Memory Guard")
    parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD_MB, help="Alerta acima de X MB")
    parser.add_argument("--kill", type=str, choices=list(BROWSERS.keys()), help="Encerrar browser")
    parser.add_argument("--restart", type=str, choices=list(BROWSERS.keys()), help="Reiniciar browser")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatorio markdown.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args()

    setup_logging(args.quiet)
    logger.info("=== Browser Memory Guard ===")

    if args.restart:
        result = restart_browser(args.restart)
        if result.get("restarted"):
            logger.info(f"Browser reiniciado com sucesso")
    elif args.kill:
        kill_browser(args.kill, dry_run=args.dry_run)
    else:
        stats = get_browser_stats()
        total_ram = sum(s["total_rss"] for s in stats)

        for s in stats:
            alert = " [ALTO]" if s["total_rss"] > args.threshold * 1024 * 1024 else ""
            logger.info(f"  {s['name']}: {s['total_rss_fmt']} ({s['processes']} proc, ~{s['estimated_tabs']} tabs){alert}")

        if args.report:
            generate_report(stats)

        if args.notify:
            notify_user(
                title=f"{USER_TAG} - Browser Memory Guard",
                msg=f"{len(stats)} browsers usando {_format_size(total_ram)} de RAM",
            )


if __name__ == "__main__":
    main()
