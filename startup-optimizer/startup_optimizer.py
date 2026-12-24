import argparse
import csv
from datetime import datetime
import logging
from pathlib import Path
import sys
import winreg

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "startup_optimizer.log"
REPORT_FILE = BASE_DIR / "startup_report.md"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

USER_TAG = "Vitória"

STARTUP_REGISTRY_KEYS = [
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
]

STARTUP_FOLDERS = [
    Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup",
]

KNOWN_SAFE_TO_DISABLE = {
    "OneDrive", "Spotify", "Discord", "Steam", "EpicGamesLauncher",
    "iTunesHelper", "AdobeAAMUpdater", "Skype", "Teams",
    "GoogleDriveSync", "Dropbox", "Slack", "Telegram",
}

KNOWN_KEEP_ENABLED = {
    "SecurityHealth", "Windows Defender", "RealTimeProtection",
    "WindowsSecurity", "igfxTray", "RtkAudProcessManager",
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


def _read_registry_key(hive: int, key_path: str) -> list[dict]:
    items = []
    try:
        key = winreg.OpenKey(hive, key_path, 0, winreg.KEY_READ)
        i = 0
        while True:
            try:
                name, value, _ = winreg.EnumValue(key, i)
                hive_name = "HKCU" if hive == winreg.HKEY_CURRENT_USER else "HKLM"
                items.append({
                    "name": name,
                    "command": value,
                    "source": f"{hive_name}\\{key_path}",
                    "type": "registry",
                })
                i += 1
            except OSError:
                break
        winreg.CloseKey(key)
    except OSError:
        pass
    return items


def get_startup_items() -> list[dict]:
    items: list[dict] = []

    for hive, key_path in STARTUP_REGISTRY_KEYS:
        items.extend(_read_registry_key(hive, key_path))

    for folder in STARTUP_FOLDERS:
        if folder.exists():
            for item in folder.iterdir():
                if item.is_file() and item.suffix.lower() in {".lnk", ".bat", ".cmd", ".exe"}:
                    items.append({
                        "name": item.stem,
                        "command": str(item),
                        "source": str(folder),
                        "type": "folder",
                    })

    return items


def classify_item(name: str) -> str:
    for safe in KNOWN_SAFE_TO_DISABLE:
        if safe.lower() in name.lower():
            return "desativável"
    for keep in KNOWN_KEEP_ENABLED:
        if keep.lower() in name.lower():
            return "essencial"
    return "avaliar"


def audit_startup(quiet: bool = False, report: bool = False) -> list[dict]:
    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(f"Auditando programas de inicialização em {run_started}")

    items = get_startup_items()
    for item in items:
        item["classification"] = classify_item(item["name"])

    essentials = [i for i in items if i["classification"] == "essencial"]
    disableable = [i for i in items if i["classification"] == "desativável"]
    to_evaluate = [i for i in items if i["classification"] == "avaliar"]

    logger.info(f"Total: {len(items)} | Essenciais: {len(essentials)} | "
                f"Desativáveis: {len(disableable)} | Avaliar: {len(to_evaluate)}")

    for item in items:
        icon = {"essencial": "🟢", "desativável": "🟡", "avaliar": "🔵"}[item["classification"]]
        logger.info(f"  {icon} {item['name']} [{item['classification']}] -> {item['command'][:80]}")

    if report:
        _generate_report(run_started, items, essentials, disableable, to_evaluate)

    return items


def _generate_report(
    run_started: str,
    items: list[dict],
    essentials: list[dict],
    disableable: list[dict],
    to_evaluate: list[dict],
) -> None:
    lines = [
        "# Relatório de Inicialização",
        "",
        f"**Data:** {run_started}  ",
        f"**Total de programas:** {len(items)}  ",
        "",
        "## Resumo",
        "",
        f"| Classificação | Quantidade |",
        f"|---|---|",
        f"| Essenciais | {len(essentials)} |",
        f"| Desativáveis | {len(disableable)} |",
        f"| Avaliar | {len(to_evaluate)} |",
        "",
    ]

    if disableable:
        lines.append("## Sugestões de desativação")
        lines.append("")
        lines.append("| Programa | Comando | Origem |")
        lines.append("|---|---|---|")
        for item in disableable:
            lines.append(f"| {item['name']} | `{item['command'][:60]}` | {item['type']} |")
        lines.append("")

    if to_evaluate:
        lines.append("## Para avaliar manualmente")
        lines.append("")
        lines.append("| Programa | Comando | Origem |")
        lines.append("|---|---|---|")
        for item in to_evaluate:
            lines.append(f"| {item['name']} | `{item['command'][:60]}` | {item['type']} |")
        lines.append("")

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"Relatório gerado em {REPORT_FILE}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audita e classifica programas de inicialização do Windows.")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--report", action="store_true", help="Gera relatório markdown.")
    parser.add_argument("--notify", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    items = audit_startup(quiet=args.quiet, report=args.report)

    disableable = [i for i in items if i["classification"] == "desativável"]
    if disableable and (not args.quiet or args.notify):
        notify_user(
            title=f"Startup: {len(disableable)} programa(s) desativáveis :3",
            message=f"Oi {USER_TAG}! Encontrei {len(disableable)} programa(s) que podem ser desativados no startup bb.",
            open_folder=BASE_DIR,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Startup Optimizer",
            action_label="Ver relatório",
        )
