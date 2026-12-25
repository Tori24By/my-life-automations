"""Service Optimizer — audit Windows services, classify by RAM impact, enable/disable."""

import argparse
import logging
import subprocess
from datetime import datetime
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "service_optimizer.log"
REPORT_FILE = BASE_DIR / "service_report.md"

USER_TAG = "Vitória"

KNOWN_HEAVY_SERVICES = {
    "SysMain": {"desc": "Superfetch - pre-carrega dados na RAM", "impact": "alto", "safe_to_disable": True},
    "WSearch": {"desc": "Windows Search Indexer", "impact": "alto", "safe_to_disable": True},
    "DiagTrack": {"desc": "Telemetria Microsoft", "impact": "medio", "safe_to_disable": True},
    "dmwappushservice": {"desc": "Push de telemetria WAP", "impact": "baixo", "safe_to_disable": True},
    "DoSvc": {"desc": "Delivery Optimization", "impact": "medio", "safe_to_disable": True},
    "WbioSrvc": {"desc": "Biometria Windows", "impact": "baixo", "safe_to_disable": True},
    "TabletInputService": {"desc": "Teclado virtual e caligrafia", "impact": "baixo", "safe_to_disable": True},
    "Fax": {"desc": "Servico de Fax", "impact": "baixo", "safe_to_disable": True},
    "RetailDemo": {"desc": "Modo demo de loja", "impact": "baixo", "safe_to_disable": True},
    "MapsBroker": {"desc": "Mapas baixados offline", "impact": "baixo", "safe_to_disable": True},
    "lfsvc": {"desc": "Geolocalizacao", "impact": "baixo", "safe_to_disable": True},
    "RemoteRegistry": {"desc": "Registro remoto", "impact": "baixo", "safe_to_disable": True},
    "XblAuthManager": {"desc": "Xbox Live Auth", "impact": "baixo", "safe_to_disable": True},
    "XblGameSave": {"desc": "Xbox Live Game Save", "impact": "baixo", "safe_to_disable": True},
}

CRITICAL_SERVICES = {
    "wuauserv", "EventLog", "PlugPlay", "RpcSs", "RpcEptMapper", "DcomLaunch",
    "LSM", "Schedule", "ProfSvc", "BrokerInfrastructure", "SystemEventsBroker",
    "Power", "Winmgmt", "WinDefend", "mpssvc", "BFE", "Dhcp", "Dnscache",
    "nsi", "LanmanWorkstation", "LanmanServer", "Themes", "AudioSrv",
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


def get_running_services() -> list[dict]:
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Service | Where-Object {$_.Status -eq 'Running'} | "
             "Select-Object Name, DisplayName, StartType | "
             "ForEach-Object { Write-Output \"$($_.Name)|$($_.DisplayName)|$($_.StartType)\" }"],
            capture_output=True, text=True, timeout=30,
        )
        services = []
        for line in result.stdout.strip().split("\n"):
            parts = line.strip().split("|")
            if len(parts) >= 3:
                name = parts[0]
                known = KNOWN_HEAVY_SERVICES.get(name, {})
                services.append({
                    "name": name,
                    "display": parts[1],
                    "start_type": parts[2],
                    "known_heavy": name in KNOWN_HEAVY_SERVICES,
                    "impact": known.get("impact", "desconhecido"),
                    "desc": known.get("desc", parts[1]),
                    "safe_to_disable": known.get("safe_to_disable", False),
                    "critical": name in CRITICAL_SERVICES,
                })
        return services
    except Exception as e:
        logger.error(f"Erro ao listar servicos: {e}")
        return []


def get_service_memory(name: str) -> int:
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-Process -ErrorAction SilentlyContinue | Where-Object {{$_.ProcessName -like '*{name}*'}}).WorkingSet64"],
            capture_output=True, text=True, timeout=10,
        )
        total = 0
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if line.isdigit():
                total += int(line)
        return total
    except Exception:
        return 0


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024**3:
        return f"{size_bytes / 1024**2:.1f} MB"
    return f"{size_bytes / 1024**3:.2f} GB"


def audit_services() -> list[dict]:
    services = get_running_services()
    heavy = [s for s in services if s["known_heavy"]]
    critical = [s for s in services if s["critical"]]

    logger.info(f"Total servicos rodando: {len(services)}")
    logger.info(f"Servicos pesados conhecidos rodando: {len(heavy)}")

    for s in heavy:
        logger.info(f"  [{s['impact'].upper():>5}] {s['name']}: {s['desc']}")

    return services


def generate_report(services: list[dict]) -> None:
    heavy = [s for s in services if s["known_heavy"]]
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write("# Relatorio de Servicos do Windows\n\n")
        f.write(f"**Data:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**Total rodando:** {len(services)}  \n")
        f.write(f"**Pesados identificados:** {len(heavy)}\n\n")
        if heavy:
            f.write("## Servicos com Alto Impacto na RAM\n\n")
            f.write("| Servico | Descricao | Impacto | Seguro Desativar |\n")
            f.write("|---------|-----------|---------|------------------|\n")
            for s in heavy:
                safe = "sim" if s["safe_to_disable"] else "nao"
                f.write(f"| `{s['name']}` | {s['desc']} | {s['impact']} | {safe} |\n")
        f.write("\n## Todos os Servicos Rodando\n\n")
        f.write("| Servico | Nome | Inicio | Critico |\n")
        f.write("|---------|------|--------|---------|\n")
        for s in services[:50]:
            crit = "sim" if s["critical"] else "-"
            f.write(f"| `{s['name']}` | {s['display']} | {s['start_type']} | {crit} |\n")
    logger.info(f"Relatorio salvo em {REPORT_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Service Optimizer")
    parser.add_argument("--report", action="store_true", help="Gera relatorio markdown.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--notify", action="store_true")
    args = parser.parse_args()

    setup_logging(args.quiet)
    logger.info("=== Service Optimizer ===")

    services = audit_services()

    if args.report:
        generate_report(services)

    if args.notify:
        heavy = [s for s in services if s["known_heavy"]]
        notify_user(
            title=f"{USER_TAG} - Service Optimizer",
            msg=f"{len(services)} servicos rodando, {len(heavy)} pesados identificados",
        )


if __name__ == "__main__":
    main()
