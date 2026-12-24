import argparse
from datetime import datetime
import logging
from pathlib import Path
import sys

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "process_sentinel.log"
REPORT_FILE = BASE_DIR / "process_report.md"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

USER_TAG = "Vitória"
DEFAULT_CPU_THRESHOLD = 80.0
DEFAULT_RAM_THRESHOLD = 80.0
DEFAULT_TOP_N = 10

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


def get_system_stats() -> dict:
    if not HAS_PSUTIL:
        return {}
    cpu_pct = psutil.cpu_percent(interval=1)
    mem = psutil.virtual_memory()
    return {
        "cpu_pct": cpu_pct,
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "ram_used_gb": round(mem.used / (1024**3), 2),
        "ram_pct": mem.percent,
    }


def get_top_processes(top_n: int = DEFAULT_TOP_N, by: str = "memory") -> list[dict]:
    if not HAS_PSUTIL:
        return []

    procs: list[dict] = []
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
        try:
            info = proc.info
            mem = info["memory_info"]
            procs.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu_pct": info["cpu_percent"] or 0.0,
                "ram_bytes": mem.rss if mem else 0,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    sort_key = "ram_bytes" if by == "memory" else "cpu_pct"
    procs.sort(key=lambda p: p[sort_key], reverse=True)
    return procs[:top_n]


def check_alerts(
    cpu_threshold: float = DEFAULT_CPU_THRESHOLD,
    ram_threshold: float = DEFAULT_RAM_THRESHOLD,
) -> dict:
    stats = get_system_stats()
    alerts = {
        "cpu_alert": stats.get("cpu_pct", 0) > cpu_threshold,
        "ram_alert": stats.get("ram_pct", 0) > ram_threshold,
        "stats": stats,
    }
    return alerts


def run_sentinel(
    cpu_threshold: float = DEFAULT_CPU_THRESHOLD,
    ram_threshold: float = DEFAULT_RAM_THRESHOLD,
    top_n: int = DEFAULT_TOP_N,
    quiet: bool = False,
    notify: bool = False,
    report: bool = False,
) -> dict:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not HAS_PSUTIL:
        logger.error("psutil não instalado. Rode: pip install psutil")
        return {}

    logger.info(f"Check de processos em {run_started}")

    stats = get_system_stats()
    top_by_ram = get_top_processes(top_n, by="memory")
    top_by_cpu = get_top_processes(top_n, by="cpu")
    alert_info = check_alerts(cpu_threshold, ram_threshold)

    logger.info(f"CPU: {stats['cpu_pct']}% | RAM: {stats['ram_pct']}% "
                f"({stats['ram_used_gb']}/{stats['ram_total_gb']} GB)")

    logger.info("Top por RAM:")
    for p in top_by_ram[:5]:
        logger.info(f"  {p['name']} (PID {p['pid']}): {_format_size(p['ram_bytes'])}")

    logger.info("Top por CPU:")
    for p in top_by_cpu[:5]:
        logger.info(f"  {p['name']} (PID {p['pid']}): {p['cpu_pct']:.1f}%")

    if report:
        _generate_report(run_started, stats, top_by_ram, top_by_cpu, alert_info)

    has_alert = alert_info["cpu_alert"] or alert_info["ram_alert"]
    if has_alert and (not quiet or notify):
        parts = []
        if alert_info["cpu_alert"]:
            parts.append(f"CPU em {stats['cpu_pct']}%")
        if alert_info["ram_alert"]:
            parts.append(f"RAM em {stats['ram_pct']}%")
        top_hog = top_by_ram[0]["name"] if top_by_ram else "desconhecido"

        notify_user(
            title="Alerta de recursos :3",
            message=f"Oi {USER_TAG}! {' e '.join(parts)}. Maior consumidor: {top_hog} bb.",
            open_folder=BASE_DIR,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Process Sentinel",
            action_label="Ver relatório",
        )

    return {"stats": stats, "alerts": alert_info, "top_ram": top_by_ram, "top_cpu": top_by_cpu}


def _generate_report(
    run_started: str,
    stats: dict,
    top_ram: list[dict],
    top_cpu: list[dict],
    alerts: dict,
) -> None:
    cpu_status = "ALERTA" if alerts["cpu_alert"] else "OK"
    ram_status = "ALERTA" if alerts["ram_alert"] else "OK"

    lines = [
        "# Relatório de Processos",
        "",
        f"**Data:** {run_started}  ",
        f"**CPU:** {stats['cpu_pct']}% ({cpu_status})  ",
        f"**RAM:** {stats['ram_pct']}% — {stats['ram_used_gb']}/{stats['ram_total_gb']} GB ({ram_status})  ",
        "",
        "## Top por RAM",
        "",
        "| Processo | PID | RAM |",
        "|---|---|---|",
    ]
    for p in top_ram:
        lines.append(f"| {p['name']} | {p['pid']} | {_format_size(p['ram_bytes'])} |")

    lines.extend([
        "",
        "## Top por CPU",
        "",
        "| Processo | PID | CPU |",
        "|---|---|---|",
    ])
    for p in top_cpu:
        lines.append(f"| {p['name']} | {p['pid']} | {p['cpu_pct']:.1f}% |")

    lines.append("")
    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"Relatório gerado em {REPORT_FILE}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monitora CPU/RAM e lista processos mais pesados.")
    parser.add_argument("--cpu-threshold", type=float, default=DEFAULT_CPU_THRESHOLD)
    parser.add_argument("--ram-threshold", type=float, default=DEFAULT_RAM_THRESHOLD)
    parser.add_argument("--top-n", type=int, default=DEFAULT_TOP_N)
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatório markdown.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    run_sentinel(
        cpu_threshold=args.cpu_threshold,
        ram_threshold=args.ram_threshold,
        top_n=args.top_n,
        quiet=args.quiet,
        notify=args.notify,
        report=args.report,
    )
