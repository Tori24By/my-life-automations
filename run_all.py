"""Orquestrador: roda todas as automações em sequência."""

import argparse
import logging
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.config import load_config
from shared.notifier import notify_user

sys.path.insert(0, str(REPO_ROOT / "downloads-organizer"))
sys.path.insert(0, str(REPO_ROOT / "duplicate-cleaner"))
sys.path.insert(0, str(REPO_ROOT / "disk-space-sentinel"))

import organizer
import cleaner
import sentinel

logger = logging.getLogger("run_all")

LOG_FILE = REPO_ROOT / "run_all.log"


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


def run_all(dry_run: bool = False, quiet: bool = False, notify: bool = True) -> None:
    cfg = load_config()
    folder = Path(cfg["general"]["downloads_folder"]).expanduser().resolve()

    logger.info("=" * 60)
    logger.info("Iniciando orquestração completa")
    logger.info("=" * 60)

    # 1. Organizar downloads
    logger.info("[1/3] Organizador de Downloads")
    moved = organizer.organize_folder(
        folder=folder,
        dry_run=dry_run or cfg["organizer"]["dry_run"],
        quiet=quiet,
        notify=False,
    )

    # 2. Limpar duplicatas e órfãos
    logger.info("[2/3] Limpador de Duplicatas")
    dups, orphans = cleaner.clean_folder(
        folder=folder,
        orphan_days=cfg["cleaner"]["orphan_days"],
        dry_run=dry_run or cfg["cleaner"]["dry_run"],
        quiet=quiet,
        notify=False,
        report=True,
    )

    # 3. Check de espaço em disco
    logger.info("[3/3] Disk Space Sentinel")
    is_alert = sentinel.run_sentinel(
        drive=Path(cfg["sentinel"]["drive"]),
        scan_folder=folder,
        min_free_pct=cfg["sentinel"]["min_free_pct"],
        top_n=cfg["sentinel"]["top_n"],
        top_files_n=cfg["sentinel"]["top_files"],
        dry_run=dry_run,
        quiet=quiet,
        notify=False,
    )

    # Resumo final com notificação única
    logger.info("=" * 60)
    logger.info(f"Resumo: {moved} organizados | {dups} duplicatas | {orphans} órfãos | disco={'ALERTA' if is_alert else 'OK'}")
    logger.info("=" * 60)

    user_tag = cfg["general"]["user_tag"]

    if not dry_run and (not quiet or notify):
        parts = []
        if moved > 0:
            parts.append(f"{moved} arquivo(s) organizados")
        if dups > 0 or orphans > 0:
            parts.append(f"{dups} duplicata(s) e {orphans} órfão(s) para _Review")
        if is_alert:
            parts.append("disco com pouco espaço")

        if parts:
            title = f"Automações concluídas, {user_tag} :3"
            msg = f"Oi {user_tag}! " + "; ".join(parts) + "."
        else:
            title = f"Tudo clean, {user_tag}!"
            msg = "Nenhuma ação necessária hoje."

        notify_user(
            title=title,
            message=msg,
            open_folder=folder,
            log_file=LOG_FILE,
            app_id="My Life Automations",
            action_label="Abrir Downloads",
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Roda todas as automações em sequência.")
    parser.add_argument("--dry-run", action="store_true", help="Simula tudo sem mover nem notificar.")
    parser.add_argument("--quiet", action="store_true", help="Suprime saída no console.")
    parser.add_argument("--notify", action="store_true", help="Força notificação mesmo com --quiet.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    run_all(dry_run=args.dry_run, quiet=args.quiet, notify=args.notify)
