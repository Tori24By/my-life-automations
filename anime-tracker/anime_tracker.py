"""Anime & Series Tracker — manage your watchlist with ratings and progress."""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG_FILE = HERE / "anime_tracker.log"
WATCHLIST_FILE = HERE / "watchlist.json"
REPORT_FILE = HERE / "watchlist_report.md"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger(__name__)

sys.path.insert(0, str(ROOT / "shared"))
try:
    from notifier import notify
except ImportError:
    def notify(*a, **kw): pass

CATEGORIES = ["anime", "dorama", "serie", "filme"]
STATUSES = ["assistindo", "completo", "pausado", "dropar", "planejado"]


def load_watchlist():
    if WATCHLIST_FILE.exists():
        try:
            return json.loads(WATCHLIST_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return []


def save_watchlist(items):
    WATCHLIST_FILE.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def add_item(title, category="anime", total_episodes=0, status="planejado", rating=0, quiet=False, do_notify=False):
    items = load_watchlist()
    entry = {
        "title": title,
        "category": category,
        "total_episodes": total_episodes,
        "current_episode": 0,
        "status": status,
        "rating": rating,
        "added": datetime.now().isoformat(timespec="seconds"),
        "updated": datetime.now().isoformat(timespec="seconds"),
    }
    items.append(entry)
    save_watchlist(items)
    if not quiet:
        log.info(f"Adicionado: {title} [{category}] — {status}")
    if do_notify:
        notify(f"Novo na watchlist!", f"{title} [{category}]", tag="anime")
    return entry


def update_progress(title, episode, quiet=False):
    items = load_watchlist()
    for item in items:
        if item["title"].lower() == title.lower():
            item["current_episode"] = episode
            item["updated"] = datetime.now().isoformat(timespec="seconds")
            if item["total_episodes"] and episode >= item["total_episodes"]:
                item["status"] = "completo"
            elif item["status"] == "planejado":
                item["status"] = "assistindo"
            save_watchlist(items)
            if not quiet:
                progress = f"{episode}/{item['total_episodes']}" if item["total_episodes"] else str(episode)
                log.info(f"Atualizado: {title} — ep {progress} [{item['status']}]")
            return item
    if not quiet:
        log.warning(f"Nao encontrado: {title}")
    return None


def set_rating(title, rating, quiet=False):
    items = load_watchlist()
    for item in items:
        if item["title"].lower() == title.lower():
            item["rating"] = min(max(rating, 0), 10)
            item["updated"] = datetime.now().isoformat(timespec="seconds")
            save_watchlist(items)
            if not quiet:
                log.info(f"Rating: {title} — {item['rating']}/10")
            return item
    return None


def show_list(category=None, status=None, quiet=False):
    items = load_watchlist()
    if category:
        items = [i for i in items if i["category"] == category]
    if status:
        items = [i for i in items if i["status"] == status]

    if not quiet:
        for item in items:
            progress = f"{item['current_episode']}/{item['total_episodes']}" if item["total_episodes"] else str(item["current_episode"])
            rating = f"{'*' * item['rating']}" if item["rating"] else "sem nota"
            print(f"  [{item['status']:10s}] {item['title']:35s} ep {progress:>7s}  {rating}  ({item['category']})")
        print(f"\n  Total: {len(items)} itens")
    return items


def generate_report():
    items = load_watchlist()
    if not items:
        log.warning("Watchlist vazia.")
        return

    by_status = {}
    by_cat = {}
    for item in items:
        by_status[item["status"]] = by_status.get(item["status"], 0) + 1
        by_cat[item["category"]] = by_cat.get(item["category"], 0) + 1

    rated = [i for i in items if i["rating"]]
    avg_rating = sum(i["rating"] for i in rated) / max(len(rated), 1)

    lines = [
        "# Watchlist Report",
        "",
        f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Resumo",
        "",
        f"- **Total:** {len(items)} titulos",
        f"- **Nota media:** {avg_rating:.1f}/10",
        f"- **Com nota:** {len(rated)}/{len(items)}",
        "",
        "## Por Status",
        "",
        "| Status | Qtd |",
        "|--------|-----|",
    ]
    for s in STATUSES:
        cnt = by_status.get(s, 0)
        if cnt:
            lines.append(f"| {s.capitalize()} | {cnt} |")

    lines.extend(["", "## Por Categoria", "", "| Categoria | Qtd |", "|-----------|-----|"])
    for c in CATEGORIES:
        cnt = by_cat.get(c, 0)
        if cnt:
            lines.append(f"| {c.capitalize()} | {cnt} |")

    lines.extend(["", "## Assistindo Agora", "", "| Titulo | Progresso | Categoria |", "|--------|-----------|-----------|"])
    for item in items:
        if item["status"] == "assistindo":
            prog = f"{item['current_episode']}/{item['total_episodes']}" if item["total_episodes"] else str(item["current_episode"])
            lines.append(f"| {item['title']} | ep {prog} | {item['category']} |")

    lines.extend(["", "## Top Rated", "", "| Titulo | Nota | Categoria | Status |", "|--------|------|-----------|--------|"])
    for item in sorted(rated, key=lambda x: -x["rating"])[:10]:
        lines.append(f"| {item['title']} | {item['rating']}/10 | {item['category']} | {item['status']} |")

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    log.info(f"Relatorio salvo em {REPORT_FILE}")


def main():
    p = argparse.ArgumentParser(description="Anime & Series Tracker")
    p.add_argument("--add", metavar="TITLE", help="Adiciona titulo")
    p.add_argument("--category", default="anime", choices=CATEGORIES)
    p.add_argument("--episodes", type=int, default=0, help="Total de episodios")
    p.add_argument("--progress", nargs=2, metavar=("TITLE", "EP"), help="Atualiza progresso")
    p.add_argument("--rate", nargs=2, metavar=("TITLE", "RATING"), help="Da nota (0-10)")
    p.add_argument("--list", action="store_true", help="Lista watchlist")
    p.add_argument("--status", choices=STATUSES, help="Filtra por status")
    p.add_argument("--report", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--notify", action="store_true")
    args = p.parse_args()

    if args.add:
        add_item(args.add, args.category, args.episodes, quiet=args.quiet, do_notify=args.notify)
    elif args.progress:
        update_progress(args.progress[0], int(args.progress[1]), args.quiet)
    elif args.rate:
        set_rating(args.rate[0], float(args.rate[1]), args.quiet)
    elif args.report:
        generate_report()
    else:
        show_list(args.category if args.category != "anime" else None, args.status, args.quiet)


if __name__ == "__main__":
    main()
