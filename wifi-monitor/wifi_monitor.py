import argparse
import csv
from datetime import datetime
import logging
from pathlib import Path
import re
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "wifi_monitor.log"
HISTORY_FILE = BASE_DIR / "wifi_history.csv"
REPORT_FILE = BASE_DIR / "wifi_report.md"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

USER_TAG = "Vitória"
SIGNAL_WARN_THRESHOLD = 50
PING_WARN_MS = 100
DEFAULT_PING_HOST = "8.8.8.8"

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


def get_wifi_info() -> dict | None:
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode != 0:
            return None

        output = result.stdout
        info: dict = {}

        patterns = {
            "ssid": r"SSID\s*:\s*(.+)",
            "bssid": r"BSSID\s*:\s*(.+)",
            "signal": r"Sinal\s*:\s*(\d+)%|Signal\s*:\s*(\d+)%",
            "channel": r"Canal\s*:\s*(\d+)|Channel\s*:\s*(\d+)",
            "band": r"Banda de rádio\s*:\s*(.+)|Radio type\s*:\s*(.+)",
            "auth": r"Autenticação\s*:\s*(.+)|Authentication\s*:\s*(.+)",
            "speed_rx": r"Taxa de recebimento.*:\s*([\d.]+)|Receive rate.*:\s*([\d.]+)",
            "speed_tx": r"Taxa de transmissão.*:\s*([\d.]+)|Transmit rate.*:\s*([\d.]+)",
        }

        for key, pattern in patterns.items():
            match = re.search(pattern, output)
            if match:
                value = next(g for g in match.groups() if g is not None)
                info[key] = value.strip()

        if "signal" in info:
            info["signal"] = int(info["signal"])

        return info if info else None
    except Exception as exc:
        logger.warning(f"Erro ao ler WiFi: {exc}")
        return None


def ping_host(host: str = DEFAULT_PING_HOST, count: int = 4) -> dict | None:
    try:
        result = subprocess.run(
            ["ping", "-n", str(count), host],
            capture_output=True, text=True, timeout=15,
        )

        output = result.stdout
        info: dict = {"host": host, "reachable": result.returncode == 0}

        avg_match = re.search(r"[Mm]édia\s*=\s*(\d+)ms|Average\s*=\s*(\d+)ms", output)
        if avg_match:
            info["avg_ms"] = int(next(g for g in avg_match.groups() if g is not None))

        loss_match = re.search(r"\((\d+)%\s*(?:de\s*)?perda|(\d+)%\s*loss", output)
        if loss_match:
            info["loss_pct"] = int(next(g for g in loss_match.groups() if g is not None))

        return info
    except Exception as exc:
        logger.warning(f"Erro ao pingar {host}: {exc}")
        return {"host": host, "reachable": False}


def save_history(wifi: dict | None, ping: dict | None) -> None:
    is_new = not HISTORY_FILE.exists()
    with HISTORY_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["timestamp", "ssid", "signal", "ping_ms", "loss_pct", "reachable"])
        writer.writerow([
            datetime.now().isoformat(),
            wifi.get("ssid", "") if wifi else "",
            wifi.get("signal", "") if wifi else "",
            ping.get("avg_ms", "") if ping else "",
            ping.get("loss_pct", "") if ping else "",
            ping.get("reachable", False) if ping else False,
        ])


def show_history(last_n: int = 10) -> list[dict]:
    if not HISTORY_FILE.exists():
        logger.info("Nenhum histórico de WiFi encontrado.")
        return []

    rows: list[dict] = []
    with HISTORY_FILE.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)

    recent = rows[-last_n:]
    logger.info(f"Últimas {len(recent)} leituras de WiFi:")
    for r in recent:
        logger.info(f"  {r['timestamp'][:19]} | {r['ssid']} | Sinal: {r['signal']}% | Ping: {r['ping_ms']}ms | Perda: {r['loss_pct']}%")

    disconnects = sum(1 for r in recent if r["reachable"] == "False")
    if disconnects > 0:
        logger.info(f"  Quedas detectadas: {disconnects}/{len(recent)}")

    return recent


def run_monitor(
    ping_host_addr: str = DEFAULT_PING_HOST,
    quiet: bool = False,
    notify: bool = False,
    report: bool = False,
) -> dict:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"Check de WiFi em {run_started}")

    wifi = get_wifi_info()
    ping = ping_host(ping_host_addr)

    save_history(wifi, ping)

    if wifi:
        logger.info(f"WiFi: {wifi.get('ssid', '?')} | Sinal: {wifi.get('signal', '?')}% | "
                     f"Banda: {wifi.get('band', '?')}")
    else:
        logger.warning("WiFi desconectado ou não disponível")

    if ping:
        logger.info(f"Ping: {ping.get('avg_ms', '?')}ms | Perda: {ping.get('loss_pct', '?')}% | "
                     f"Alcançável: {ping.get('reachable')}")

    alerts: list[str] = []

    if wifi and isinstance(wifi.get("signal"), int) and wifi["signal"] < SIGNAL_WARN_THRESHOLD:
        alerts.append(f"Sinal fraco: {wifi['signal']}%")

    if ping and not ping.get("reachable"):
        alerts.append("Sem conexão com a internet")
    elif ping and ping.get("avg_ms", 0) > PING_WARN_MS:
        alerts.append(f"Latência alta: {ping['avg_ms']}ms")
    if ping and ping.get("loss_pct", 0) > 10:
        alerts.append(f"Perda de pacotes: {ping['loss_pct']}%")

    if report:
        _generate_report(run_started, wifi, ping, alerts)

    if alerts and (not quiet or notify):
        notify_user(
            title="Alerta de WiFi :3",
            message=f"Oi {USER_TAG}! " + "; ".join(alerts) + " bb.",
            open_folder=BASE_DIR,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="WiFi Monitor",
            action_label="Ver log",
        )

    return {"wifi": wifi, "ping": ping, "alerts": alerts}


def _generate_report(
    run_started: str,
    wifi: dict | None,
    ping: dict | None,
    alerts: list[str],
) -> None:
    lines = [
        "# Relatório de WiFi",
        "",
        f"**Data:** {run_started}  ",
    ]

    if wifi:
        lines.extend([
            f"**Rede:** {wifi.get('ssid', '?')}  ",
            f"**Sinal:** {wifi.get('signal', '?')}%  ",
            f"**Banda:** {wifi.get('band', '?')}  ",
            f"**Velocidade RX/TX:** {wifi.get('speed_rx', '?')}/{wifi.get('speed_tx', '?')} Mbps  ",
        ])

    if ping:
        lines.extend([
            f"**Ping:** {ping.get('avg_ms', '?')}ms  ",
            f"**Perda:** {ping.get('loss_pct', '?')}%  ",
            f"**Conexão:** {'OK' if ping.get('reachable') else 'FALHA'}  ",
        ])

    if alerts:
        lines.extend(["", "## Alertas", ""])
        for a in alerts:
            lines.append(f"- {a}")

    lines.append("")
    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"Relatório gerado em {REPORT_FILE}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Monitora qualidade do WiFi, ping e perdas.")
    parser.add_argument("--ping-host", default=DEFAULT_PING_HOST, help="Host para teste de ping.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--history", type=int, nargs="?", const=10, default=None)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    if args.history is not None:
        show_history(last_n=args.history)
    else:
        run_monitor(
            ping_host_addr=args.ping_host,
            quiet=args.quiet,
            notify=args.notify,
            report=args.report,
        )
