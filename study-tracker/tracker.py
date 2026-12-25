"""Study Tracker — log and analyze study sessions across subjects."""

import argparse
import csv
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG_FILE = HERE / "tracker.log"
SESSIONS_CSV = HERE / "sessions.csv"
REPORT_FILE = HERE / "study_report.md"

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

SUBJECTS = {
    "redes": "Redes de Computadores",
    "prog": "Programacao",
    "bd": "Banco de Dados",
    "so": "Sistemas Operacionais",
    "eng": "Engenharia de Software",
    "math": "Matematica",
    "elet": "Eletronica / Circuitos",
    "outro": "Outro",
}


def format_duration(minutes):
    h, m = divmod(int(minutes), 60)
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}min"


def log_session(subject, minutes, notes="", quiet=False, do_notify=False):
    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "subject": subject,
        "minutes": minutes,
        "notes": notes,
    }
    exists = SESSIONS_CSV.exists()
    with open(SESSIONS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["timestamp", "subject", "minutes", "notes"])
        if not exists:
            w.writeheader()
        w.writerow(entry)
    if not quiet:
        log.info(f"Sessao registrada: {subject} — {format_duration(minutes)}")
    if do_notify:
        notify("Sessao de estudo registrada!", f"{subject}: {format_duration(minutes)}", tag="study")
    return entry


def show_summary(quiet=False):
    if not SESSIONS_CSV.exists():
        print("Nenhuma sessao registrada.")
        return {}
    with open(SESSIONS_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    by_subject = {}
    for r in rows:
        subj = r["subject"]
        mins = float(r["minutes"])
        by_subject[subj] = by_subject.get(subj, 0) + mins

    total = sum(by_subject.values())
    if not quiet:
        print(f"\n  Total: {format_duration(total)} em {len(rows)} sessoes\n")
        for subj, mins in sorted(by_subject.items(), key=lambda x: -x[1]):
            pct = mins / total * 100 if total else 0
            bar = "#" * int(pct / 5)
            print(f"  {subj:30s} {format_duration(mins):>8s} ({pct:4.1f}%) {bar}")
    return by_subject


def generate_report():
    if not SESSIONS_CSV.exists():
        log.warning("Sem sessoes para gerar relatorio.")
        return
    with open(SESSIONS_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    by_subject = {}
    by_week = {}
    for r in rows:
        subj = r["subject"]
        mins = float(r["minutes"])
        by_subject[subj] = by_subject.get(subj, 0) + mins
        week = r["timestamp"][:10]
        by_week[week] = by_week.get(week, 0) + mins

    total = sum(by_subject.values())
    lines = [
        "# Relatorio de Estudo",
        "",
        f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Resumo Geral",
        "",
        f"- **Total de sessoes:** {len(rows)}",
        f"- **Tempo total:** {format_duration(total)}",
        f"- **Media por sessao:** {format_duration(total/max(len(rows),1))}",
        "",
        "## Tempo por Disciplina",
        "",
        "| Disciplina | Tempo | Sessoes | % do Total |",
        "|------------|-------|---------|------------|",
    ]
    for subj, mins in sorted(by_subject.items(), key=lambda x: -x[1]):
        cnt = sum(1 for r in rows if r["subject"] == subj)
        pct = mins / total * 100 if total else 0
        lines.append(f"| {subj} | {format_duration(mins)} | {cnt} | {pct:.1f}% |")

    lines.extend([
        "",
        "## Atividade por Dia",
        "",
        "| Data | Tempo |",
        "|------|-------|",
    ])
    for day, mins in sorted(by_week.items())[-14:]:
        lines.append(f"| {day} | {format_duration(mins)} |")

    lines.extend([
        "",
        "## Ultimas 10 Sessoes",
        "",
        "| Data | Disciplina | Duracao | Notas |",
        "|------|------------|---------|-------|",
    ])
    for r in rows[-10:]:
        lines.append(f"| {r['timestamp'][:16]} | {r['subject']} | {r['minutes']}min | {r.get('notes','')} |")

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    log.info(f"Relatorio salvo em {REPORT_FILE}")


def main():
    p = argparse.ArgumentParser(description="Study Session Tracker")
    p.add_argument("--log", nargs=2, metavar=("SUBJECT", "MINUTES"), help="Registra sessao")
    p.add_argument("--notes", default="", help="Notas da sessao")
    p.add_argument("--summary", action="store_true", help="Resumo por disciplina")
    p.add_argument("--report", action="store_true", help="Gera relatorio markdown")
    p.add_argument("--subjects", action="store_true", help="Lista disciplinas")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--notify", action="store_true")
    args = p.parse_args()

    if args.subjects:
        for key, name in SUBJECTS.items():
            print(f"  {key:8s} -> {name}")
    elif args.log:
        subj, mins = args.log
        subj = SUBJECTS.get(subj, subj)
        log_session(subj, float(mins), args.notes, args.quiet, args.notify)
    elif args.summary:
        show_summary(args.quiet)
    elif args.report:
        generate_report()
    else:
        show_summary(args.quiet)


if __name__ == "__main__":
    main()
