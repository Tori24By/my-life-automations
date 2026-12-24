import argparse
import csv
from datetime import datetime
import logging
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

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
LOG_FILE = BASE_DIR / "battery_monitor.log"
HISTORY_FILE = BASE_DIR / "battery_history.csv"
REPORT_FILE = BASE_DIR / "battery_report.md"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

USER_TAG = "Vitória"
LOW_BATTERY_PCT = 20
HIGH_BATTERY_PCT = 80
ALWAYS_PLUGGED_WARN_HOURS = 3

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


def get_battery_status() -> dict | None:
    if not HAS_PSUTIL:
        return None
    battery = psutil.sensors_battery()
    if battery is None:
        return None
    return {
        "percent": battery.percent,
        "plugged": battery.power_plugged,
        "secs_left": battery.secsleft if battery.secsleft != psutil.POWER_TIME_UNLIMITED else -1,
    }


def get_battery_health() -> dict | None:
    try:
        result = subprocess.run(
            ["powershell", "-Command",
             "Get-WmiObject -Class Win32_Battery | Select-Object EstimatedChargeRemaining, DesignCapacity, FullChargeCapacity, Status | ConvertTo-Xml -As String"],
            capture_output=True, text=True, timeout=15,
        )
        if result.returncode != 0:
            return None

        root = ET.fromstring(result.stdout)
        obj = root.find(".//Object")
        if obj is None:
            return None

        props = {}
        for prop in obj.findall("Property"):
            name = prop.get("Name", "")
            props[name] = prop.text

        design = int(props.get("DesignCapacity") or 0)
        full = int(props.get("FullChargeCapacity") or 0)

        health_pct = round((full / design) * 100, 1) if design > 0 else 0.0

        return {
            "design_capacity": design,
            "full_charge_capacity": full,
            "health_pct": health_pct,
            "status": props.get("Status", "Unknown"),
        }
    except Exception as exc:
        logger.warning(f"Não foi possível obter saúde da bateria: {exc}")
        return None


def save_history(status: dict, health: dict | None) -> None:
    is_new = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["timestamp", "percent", "plugged", "health_pct"])
        writer.writerow([
            datetime.now().isoformat(),
            status["percent"],
            status["plugged"],
            health["health_pct"] if health else "",
        ])


def show_history(last_n: int = 10) -> list[dict]:
    if not HISTORY_FILE.exists():
        logger.info("Nenhum histórico de bateria encontrado.")
        return []

    rows: list[dict] = []
    with HISTORY_FILE.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)

    recent = rows[-last_n:]
    logger.info(f"Últimas {len(recent)} leituras de bateria:")
    for r in recent:
        plugged = "plugado" if r["plugged"] == "True" else "bateria"
        logger.info(f"  {r['timestamp'][:19]} | {r['percent']}% | {plugged}")

    plugged_count = sum(1 for r in recent if r["plugged"] == "True")
    if len(recent) > 0:
        plugged_ratio = plugged_count / len(recent) * 100
        logger.info(f"  Uso plugado: {plugged_ratio:.0f}% das leituras")

    return recent


def run_monitor(
    quiet: bool = False,
    notify: bool = False,
    report: bool = False,
) -> dict:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"Check de bateria em {run_started}")

    status = get_battery_status()
    if status is None:
        logger.error("Não foi possível ler a bateria (psutil não instalado ou sem bateria).")
        return {}

    health = get_battery_health()

    save_history(status, health)

    plugged_str = "plugado" if status["plugged"] else "na bateria"
    logger.info(f"Bateria: {status['percent']}% | {plugged_str}")
    if health:
        logger.info(f"Saúde: {health['health_pct']}% | Design: {health['design_capacity']} mWh | Full: {health['full_charge_capacity']} mWh")

    alerts: list[str] = []

    if status["percent"] <= LOW_BATTERY_PCT and not status["plugged"]:
        alerts.append(f"Bateria baixa: {status['percent']}%")

    if status["percent"] >= HIGH_BATTERY_PCT and status["plugged"]:
        alerts.append(f"Bateria em {status['percent']}% e ainda plugada — considere desconectar")

    if health and health["health_pct"] < 60:
        alerts.append(f"Saúde da bateria degradada: {health['health_pct']}%")

    if report:
        _generate_report(run_started, status, health, alerts)

    if alerts and (not quiet or notify):
        notify_user(
            title="Alerta de bateria :3",
            message=f"Oi {USER_TAG}! " + "; ".join(alerts) + " bb.",
            open_folder=BASE_DIR,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Battery Monitor",
            action_label="Ver log",
        )

    return {"status": status, "health": health, "alerts": alerts}


def _generate_report(
    run_started: str,
    status: dict,
    health: dict | None,
    alerts: list[str],
) -> None:
    plugged_str = "Plugado" if status["plugged"] else "Na bateria"
    lines = [
        "# Relatório de Bateria",
        "",
        f"**Data:** {run_started}  ",
        f"**Carga:** {status['percent']}%  ",
        f"**Estado:** {plugged_str}  ",
    ]

    if health:
        lines.extend([
            f"**Saúde:** {health['health_pct']}%  ",
            f"**Capacidade design:** {health['design_capacity']} mWh  ",
            f"**Capacidade atual:** {health['full_charge_capacity']} mWh  ",
        ])

    if alerts:
        lines.extend(["", "## Alertas", ""])
        for a in alerts:
            lines.append(f"- {a}")

    lines.append("")
    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"Relatório gerado em {REPORT_FILE}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monitora bateria, saúde e hábitos de carga.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatório markdown.")
    parser.add_argument("--history", type=int, nargs="?", const=10, default=None,
                        help="Mostra últimas N leituras.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    if args.history is not None:
        show_history(last_n=args.history)
    else:
        run_monitor(quiet=args.quiet, notify=args.notify, report=args.report)
