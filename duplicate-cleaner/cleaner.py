import argparse
from datetime import datetime, timedelta
import hashlib
import logging
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.notifier import notify_user

BASE_DIR = Path(__file__).resolve().parent
LOG_FILE = BASE_DIR / "cleaner.log"
ICON_FILE = BASE_DIR / "assets" / "icon.png"

DEFAULT_TARGET = Path.home() / "Downloads"
DEFAULT_ORPHAN_DAYS = 3
NOTIFY_ON_EMPTY = False
USER_TAG = "Vitória"

TEMP_EXTENSIONS = {".crdownload", ".part", ".tmp"}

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


def file_sha256(path: Path, chunk_size: int = 8192) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def get_unique_path(destination: Path) -> Path:
    if not destination.exists():
        return destination

    counter = 1
    while True:
        candidate = destination.parent / f"{destination.stem}_{counter}{destination.suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def build_cute_message(duplicates: int, orphans: int, errors: int) -> tuple[str, str]:
    total = duplicates + orphans
    if total == 0 and errors == 0:
        return (
            f"Tudo clean por aqui, {USER_TAG}!",
            "Nenhuma duplicata ou órfão encontrado hoje.",
        )

    title = "Limpeza em _Review concluída :3"
    if errors == 0:
        msg = (
            f"Oi {USER_TAG}! Mandei {duplicates} duplicata(s) e {orphans} órfão(s) "
            f"para _Review para você bb."
        )
    else:
        msg = (
            f"Oi {USER_TAG}! Mandei {duplicates} duplicata(s) e {orphans} órfão(s), "
            f"mas {errors} ficaram travados bb, olha o cleaner.log."
        )
    return title, msg


def clean_folder(
    folder: Path,
    orphan_days: int = DEFAULT_ORPHAN_DAYS,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
) -> tuple[int, int]:
    if not folder.exists():
        logger.error(f"Pasta não encontrada: {folder}")
        return 0, 0

    run_started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logger.info(
        f"Iniciando limpeza em {run_started} | folder={folder} | "
        f"orphan_days={orphan_days} | dry_run={dry_run}"
    )

    review_dir = folder / "_Review"
    cutoff = datetime.now() - timedelta(days=orphan_days)
    seen_hashes: dict[tuple[int, str], Path] = {}

    duplicates = 0
    orphans = 0
    errors = 0

    for item in folder.rglob("*"):
        if not item.is_file() or review_dir in item.parents:
            continue

        suffix = item.suffix.lower()

        # 1. Downloads temporários órfãos antigos
        if suffix in TEMP_EXTENSIONS:
            try:
                modified = datetime.fromtimestamp(item.stat().st_mtime)
            except OSError as exc:
                errors += 1
                logger.error(f"[ERROR] {item}: {exc}")
                continue

            if modified < cutoff:
                target = get_unique_path(review_dir / "orphans" / item.name)
                if dry_run:
                    logger.info(f"[DRY RUN][ORPHAN] {item} -> {target}")
                    orphans += 1
                    continue
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(item), str(target))
                    logger.info(f"[MOVED][ORPHAN] {item} -> {target}")
                    orphans += 1
                except OSError as exc:
                    errors += 1
                    logger.error(f"[ERROR][ORPHAN] {item}: {exc}")
            continue

        # 2. Duplicatas por tamanho + SHA-256
        try:
            size = item.stat().st_size
            key = (size, file_sha256(item))
        except OSError as exc:
            errors += 1
            logger.error(f"[ERROR] {item}: {exc}")
            continue

        if key in seen_hashes:
            target = get_unique_path(review_dir / "duplicates" / item.name)
            if dry_run:
                logger.info(f"[DRY RUN][DUP] {item} (igual a {seen_hashes[key]}) -> {target}")
                duplicates += 1
                continue
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(item), str(target))
                logger.info(f"[MOVED][DUP] {item} -> {target}")
                duplicates += 1
            except OSError as exc:
                errors += 1
                logger.error(f"[ERROR][DUP] {item}: {exc}")
        else:
            seen_hashes[key] = item

    logger.info(
        f"Finalizado | duplicatas={duplicates} | orfaos={orphans} | "
        f"erros={errors} | dry_run={dry_run}"
    )

    should_notify = (
        (not dry_run)
        and (not quiet or notify)
        and ((duplicates + orphans) > 0 or NOTIFY_ON_EMPTY)
    )
    if should_notify:
        title, msg = build_cute_message(duplicates, orphans, errors)
        notify_user(
            title=title,
            message=msg,
            open_folder=review_dir,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Limpador de Duplicatas",
            action_label="Abrir _Review",
        )

    return duplicates, orphans


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Move duplicatas por SHA-256 e órfãos antigos para _Review."
    )
    parser.add_argument(
        "--folder",
        type=Path,
        default=DEFAULT_TARGET,
        help="Pasta alvo (padrão: ~/Downloads).",
    )
    parser.add_argument(
        "--orphan-days",
        type=int,
        default=DEFAULT_ORPHAN_DAYS,
        help="Idade mínima em dias para temporários órfãos.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula a limpeza sem mover arquivos nem notificar.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suprime saída no console (mantém o log em arquivo).",
    )
    parser.add_argument(
        "--notify",
        action="store_true",
        help="Força exibição da notificação mesmo quando --quiet estiver ativo.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)
    clean_folder(
        folder=args.folder.expanduser().resolve(),
        orphan_days=args.orphan_days,
        dry_run=args.dry_run,
        quiet=args.quiet,
        notify=args.notify,
    )
