"""Pomodoro Timer — focused study sessions with break reminders."""

import argparse
import csv
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG_FILE = HERE / "pomodoro.log"
HISTORY_CSV = HERE / "pomodoro_history.csv"
REPORT_FILE = HERE / "pomodoro_report.md"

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


def format_duration(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m {s:02d}s"


def run_pomodoro(work_min=25, break_min=5, cycles=4, subject="Estudo", quiet=False, do_notify=False, dry_run=False):
    sessions = []
    for cycle in range(1, cycles + 1):
        if not quiet:
            log.info(f"Pomodoro {cycle}/{cycles}: {subject} — {work_min}min de foco")

        if dry_run:
            log.info(f"[DRY-RUN] Pularia {work_min}min de trabalho + {break_min}min de pausa")
            sessions.append({
                "cycle": cycle,
                "subject": subject,
                "work_min": work_min,
                "break_min": break_min,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "completed": True,
            })
            continue

        start = time.time()
        try:
            time.sleep(work_min * 60)
        except KeyboardInterrupt:
            elapsed = time.time() - start
            log.info(f"Sessao interrompida apos {format_duration(elapsed)}")
            sessions.append({
                "cycle": cycle, "subject": subject,
                "work_min": round(elapsed / 60, 1), "break_min": 0,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "completed": False,
            })
            break

        sessions.append({
            "cycle": cycle, "subject": subject,
            "work_min": work_min, "break_min": break_min,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "completed": True,
        })

        if do_notify:
            notify(f"Pomodoro {cycle}/{cycles} completo!", f"Hora da pausa de {break_min}min", tag="pomodoro")

        if cycle < cycles:
            if not quiet:
                log.info(f"Pausa de {break_min}min...")
            try:
                time.sleep(break_min * 60)
            except KeyboardInterrupt:
                log.info("Pausa interrompida.")
                break

    save_history(sessions)
    total_min = sum(s["work_min"] for s in sessions)
    completed = sum(1 for s in sessions if s["completed"])
    if not quiet:
        log.info(f"Resumo: {completed}/{len(sessions)} pomodoros, {format_duration(total_min*60)} de foco")
    if do_notify:
        notify("Sessao Pomodoro finalizada!", f"{completed} pomodoros, {format_duration(total_min*60)} de foco", tag="pomodoro")
    return sessions


def save_history(sessions):
    exists = HISTORY_CSV.exists()
    with open(HISTORY_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["timestamp", "cycle", "subject", "work_min", "break_min", "completed"])
        if not exists:
            w.writeheader()
        for s in sessions:
            w.writerow(s)


def show_history(n=10):
    if not HISTORY_CSV.exists():
        print("Nenhum historico encontrado.")
        return
    with open(HISTORY_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows[-n:]:
        status = "OK" if row["completed"] == "True" else "PARCIAL"
        print(f"  [{status}] {row['timestamp']} — {row['subject']} ({row['work_min']}min)")
    total = sum(float(r["work_min"]) for r in rows)
    print(f"\nTotal acumulado: {format_duration(total*60)} em {len(rows)} sessoes")


def generate_report():
    if not HISTORY_CSV.exists():
        log.warning("Sem historico para gerar relatorio.")
        return
    with open(HISTORY_CSV, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    total_min = sum(float(r["work_min"]) for r in rows)
    completed = sum(1 for r in rows if r["completed"] == "True")
    subjects = {}
    for r in rows:
        subj = r["subject"]
        subjects[subj] = subjects.get(subj, 0) + float(r["work_min"])

    lines = [
        f"# Relatorio Pomodoro",
        f"",
        f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"",
        f"## Resumo",
        f"",
        f"- **Total de sessoes:** {len(rows)}",
        f"- **Completas:** {completed} ({round(completed/max(len(rows),1)*100)}%)",
        f"- **Tempo total de foco:** {format_duration(total_min*60)}",
        f"",
        f"## Tempo por Assunto",
        f"",
        f"| Assunto | Tempo | Sessoes |",
        f"|---------|-------|---------|",
    ]
    for subj, mins in sorted(subjects.items(), key=lambda x: -x[1]):
        cnt = sum(1 for r in rows if r["subject"] == subj)
        lines.append(f"| {subj} | {format_duration(mins*60)} | {cnt} |")

    lines.extend([
        f"",
        f"## Ultimas 10 Sessoes",
        f"",
        f"| Data | Assunto | Duracao | Status |",
        f"|------|---------|---------|--------|",
    ])
    for r in rows[-10:]:
        status = "Completa" if r["completed"] == "True" else "Parcial"
        lines.append(f"| {r['timestamp'][:16]} | {r['subject']} | {r['work_min']}min | {status} |")

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    log.info(f"Relatorio salvo em {REPORT_FILE}")


def main():
    p = argparse.ArgumentParser(description="Pomodoro Timer")
    p.add_argument("--work", type=int, default=25, help="Minutos de foco (default: 25)")
    p.add_argument("--break", type=int, default=5, dest="break_min", help="Minutos de pausa (default: 5)")
    p.add_argument("--cycles", type=int, default=4, help="Numero de ciclos (default: 4)")
    p.add_argument("--subject", default="Estudo", help="Assunto da sessao")
    p.add_argument("--dry-run", action="store_true", help="Simula sem esperar")
    p.add_argument("--history", nargs="?", const=10, type=int, help="Mostra historico")
    p.add_argument("--report", action="store_true", help="Gera relatorio")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--notify", action="store_true")
    args = p.parse_args()

    if args.history is not None:
        show_history(args.history)
    elif args.report:
        generate_report()
    else:
        run_pomodoro(args.work, args.break_min, args.cycles, args.subject, args.quiet, args.notify, args.dry_run)


if __name__ == "__main__":
    main()
