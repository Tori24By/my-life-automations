import argparse
from collections import defaultdict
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
REPORT_FILE = BASE_DIR / "cleanup_report.md"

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


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024**2:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024**3:
        return f"{size_bytes / 1024**2:.1f} MB"
    return f"{size_bytes / 1024**3:.2f} GB"


def clean_folder(
    folder: Path,
    orphan_days: int = DEFAULT_ORPHAN_DAYS,
    dry_run: bool = False,
    quiet: bool = False,
    notify: bool = False,
    report: bool = False,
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

    duplicates = 0
    orphans = 0
    errors = 0
    bytes_recovered = 0
    dup_details: list[dict] = []
    orphan_details: list[dict] = []

    # Phase 1: collect all regular files, separate temp from normal
    regular_files: list[Path] = []
    temp_files: list[Path] = []

    for item in folder.rglob("*"):
        if not item.is_file() or review_dir in item.parents:
            continue
        if item.suffix.lower() in TEMP_EXTENSIONS:
            temp_files.append(item)
        else:
            regular_files.append(item)

    # Phase 2: orphan temp files
    for item in temp_files:
        try:
            modified = datetime.fromtimestamp(item.stat().st_mtime)
        except OSError as exc:
            errors += 1
            logger.error(f"[ERROR] {item}: {exc}")
            continue

        if modified < cutoff:
            target = get_unique_path(review_dir / "orphans" / item.name)
            size = item.stat().st_size
            if dry_run:
                logger.info(f"[DRY RUN][ORPHAN] {item} -> {target}")
                orphans += 1
                orphan_details.append({"name": item.name, "size": size, "age_days": (datetime.now() - modified).days})
                bytes_recovered += size
                continue
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(item), str(target))
                logger.info(f"[MOVED][ORPHAN] {item} -> {target}")
                orphans += 1
                bytes_recovered += size
                orphan_details.append({"name": item.name, "size": size, "age_days": (datetime.now() - modified).days})
            except OSError as exc:
                errors += 1
                logger.error(f"[ERROR][ORPHAN] {item}: {exc}")

    # Phase 3: duplicates with size pre-filter (only hash files that share a size)
    size_groups: dict[int, list[Path]] = defaultdict(list)
    for item in regular_files:
        try:
            size_groups[item.stat().st_size].append(item)
        except OSError:
            continue

    seen_hashes: dict[tuple[int, str], Path] = {}
    hashed_count = 0

    for size, group in size_groups.items():
        if len(group) < 2:
            continue

        for item in group:
            try:
                key = (size, file_sha256(item))
                hashed_count += 1
            except OSError as exc:
                errors += 1
                logger.error(f"[ERROR] {item}: {exc}")
                continue

            if key in seen_hashes:
                target = get_unique_path(review_dir / "duplicates" / item.name)
                if dry_run:
                    logger.info(f"[DRY RUN][DUP] {item} (igual a {seen_hashes[key]}) -> {target}")
                    duplicates += 1
                    dup_details.append({"duplicate": item.name, "original": seen_hashes[key].name, "size": size})
                    bytes_recovered += size
                    continue
                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(item), str(target))
                    logger.info(f"[MOVED][DUP] {item} -> {target}")
                    duplicates += 1
                    bytes_recovered += size
                    dup_details.append({"duplicate": item.name, "original": seen_hashes[key].name, "size": size})
                except OSError as exc:
                    errors += 1
                    logger.error(f"[ERROR][DUP] {item}: {exc}")
            else:
                seen_hashes[key] = item

    skipped = len(regular_files) - hashed_count
    logger.info(
        f"Finalizado | duplicatas={duplicates} | orfaos={orphans} | "
        f"erros={errors} | hashes={hashed_count} | pulados_prefiltro={skipped} | "
        f"espaco_recuperado={_format_size(bytes_recovered)} | dry_run={dry_run}"
    )

    if report:
        _generate_report(run_started, folder, duplicates, orphans, errors,
                         bytes_recovered, skipped, hashed_count,
                         dup_details, orphan_details)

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


def _generate_report(
    run_started: str,
    folder: Path,
    duplicates: int,
    orphans: int,
    errors: int,
    bytes_recovered: int,
    skipped: int,
    hashed: int,
    dup_details: list[dict],
    orphan_details: list[dict],
) -> None:
    lines = [
        f"# Relatório de Limpeza",
        f"",
        f"**Data:** {run_started}  ",
        f"**Pasta:** `{folder}`  ",
        f"**Espaço recuperado:** {_format_size(bytes_recovered)}  ",
        f"",
        f"## Resumo",
        f"",
        f"| Métrica | Valor |",
        f"|---|---|",
        f"| Duplicatas movidas | {duplicates} |",
        f"| Órfãos movidos | {orphans} |",
        f"| Erros | {errors} |",
        f"| Arquivos hasheados | {hashed} |",
        f"| Pulados (tamanho único) | {skipped} |",
        f"",
    ]

    if dup_details:
        lines.append("## Duplicatas encontradas")
        lines.append("")
        lines.append("| Duplicata | Original | Tamanho |")
        lines.append("|---|---|---|")
        for d in dup_details:
            lines.append(f"| {d['duplicate']} | {d['original']} | {_format_size(d['size'])} |")
        lines.append("")

    if orphan_details:
        lines.append("## Órfãos removidos")
        lines.append("")
        lines.append("| Arquivo | Tamanho | Idade |")
        lines.append("|---|---|---|")
        for o in orphan_details:
            lines.append(f"| {o['name']} | {_format_size(o['size'])} | {o['age_days']} dias |")
        lines.append("")

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    logger.info(f"Relatório gerado em {REPORT_FILE}")


def purge_review(folder: Path, quiet: bool = False, notify: bool = False) -> int:
    review_dir = folder / "_Review"
    if not review_dir.exists():
        logger.info("Pasta _Review não encontrada. Nada para limpar.")
        return 0

    count = 0
    total_bytes = 0
    for item in review_dir.rglob("*"):
        if item.is_file():
            try:
                total_bytes += item.stat().st_size
                item.unlink()
                count += 1
            except OSError as exc:
                logger.error(f"[PURGE ERROR] {item}: {exc}")

    for d in sorted(review_dir.rglob("*"), reverse=True):
        if d.is_dir():
            try:
                d.rmdir()
            except OSError:
                pass
    try:
        review_dir.rmdir()
    except OSError:
        pass

    logger.info(f"Purge concluído | {count} arquivos removidos | {_format_size(total_bytes)} liberados")

    if not quiet or notify:
        notify_user(
            title="Purge concluído :3",
            message=f"Oi {USER_TAG}! Limpei {count} arquivo(s) da _Review, liberando {_format_size(total_bytes)} bb.",
            open_folder=folder,
            log_file=LOG_FILE,
            icon_file=ICON_FILE,
            app_id="Limpador de Duplicatas",
            action_label="Abrir pasta",
        )

    return count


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
    parser.add_argument(
        "--report",
        action="store_true",
        help="Gera relatório markdown detalhado em cleanup_report.md.",
    )
    parser.add_argument(
        "--purge",
        action="store_true",
        help="Apaga definitivamente tudo em _Review/ (duplicatas já confirmadas).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    setup_logging(quiet=args.quiet)

    if args.purge:
        purge_review(
            folder=args.folder.expanduser().resolve(),
            quiet=args.quiet,
            notify=args.notify,
        )
    else:
        clean_folder(
            folder=args.folder.expanduser().resolve(),
            orphan_days=args.orphan_days,
            dry_run=args.dry_run,
            quiet=args.quiet,
            notify=args.notify,
            report=args.report,
        )
