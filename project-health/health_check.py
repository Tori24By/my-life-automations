"""Project Health Checker — audits project structure, deps and best practices."""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG_FILE = HERE / "health.log"
REPORT_FILE = HERE / "health_report.md"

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


CHECKS = [
    ("README.md", "Documentacao basica"),
    (".gitignore", "Git ignore configurado"),
    ("requirements.txt", "Dependencias listadas"),
    ("pyproject.toml", "Projeto configurado (pyproject)"),
    ("setup.py", "Setup.py presente"),
    ("tests", "Pasta de testes"),
    (".env.example", "Exemplo de variaveis de ambiente"),
    ("Dockerfile", "Docker configurado"),
    (".github", "GitHub Actions/configs"),
    ("LICENSE", "Licenca definida"),
]


def check_project(project_path):
    p = Path(project_path)
    if not p.exists():
        return {"path": str(p), "name": p.name, "exists": False, "score": 0, "checks": []}

    results = []
    for item, desc in CHECKS:
        exists = (p / item).exists()
        results.append({"item": item, "desc": desc, "ok": exists})

    has_tests = (p / "tests").exists() or any(p.glob("test_*.py")) or any(p.glob("**/test_*.py"))
    py_files = list(p.glob("**/*.py"))
    total_lines = 0
    for f in py_files:
        try:
            total_lines += len(f.read_text(encoding="utf-8", errors="ignore").splitlines())
        except Exception:
            pass

    score = sum(1 for r in results if r["ok"]) / max(len(results), 1) * 100

    return {
        "path": str(p),
        "name": p.name,
        "exists": True,
        "score": round(score),
        "checks": results,
        "py_files": len(py_files),
        "total_lines": total_lines,
        "has_tests": has_tests,
    }


def scan_projects(base_path, quiet=False, do_notify=False):
    base = Path(base_path)
    projects = []
    for d in sorted(base.iterdir()):
        if d.is_dir() and not d.name.startswith(".") and d.name != "__pycache__":
            info = check_project(d)
            if info["exists"]:
                projects.append(info)
                if not quiet:
                    emoji = "OK" if info["score"] >= 60 else "!!"
                    log.info(f"  [{emoji}] {info['name']:30s} score: {info['score']}%  ({info['py_files']} py files)")

    if not quiet:
        avg = sum(p["score"] for p in projects) / max(len(projects), 1)
        log.info(f"\nMedia de saude: {avg:.0f}% em {len(projects)} projetos")
    if do_notify:
        notify("Health Check completo!", f"{len(projects)} projetos analisados", tag="health")
    return projects


def generate_report(projects):
    avg = sum(p["score"] for p in projects) / max(len(projects), 1)
    lines = [
        "# Relatorio de Saude dos Projetos",
        "",
        f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## Resumo",
        "",
        f"- **Projetos analisados:** {len(projects)}",
        f"- **Score medio:** {avg:.0f}%",
        f"- **Total de arquivos Python:** {sum(p.get('py_files', 0) for p in projects)}",
        f"- **Total de linhas:** {sum(p.get('total_lines', 0) for p in projects):,}",
        "",
        "## Scores",
        "",
        "| Projeto | Score | Arquivos | Linhas | Testes |",
        "|---------|-------|----------|--------|--------|",
    ]
    for p in sorted(projects, key=lambda x: -x["score"]):
        tests = "Sim" if p.get("has_tests") else "Nao"
        lines.append(f"| {p['name']} | {p['score']}% | {p.get('py_files', 0)} | {p.get('total_lines', 0):,} | {tests} |")

    lines.extend(["", "## Detalhes", ""])
    for p in sorted(projects, key=lambda x: -x["score"])[:8]:
        lines.append(f"### {p['name']} ({p['score']}%)")
        lines.append("")
        for c in p["checks"]:
            icon = "OK" if c["ok"] else "FALTA"
            lines.append(f"- [{icon}] {c['desc']} (`{c['item']}`)")
        lines.append("")

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    log.info(f"Relatorio salvo em {REPORT_FILE}")


def main():
    p = argparse.ArgumentParser(description="Project Health Checker")
    p.add_argument("--target", default=str(ROOT), help="Pasta com projetos")
    p.add_argument("--report", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--notify", action="store_true")
    args = p.parse_args()

    projects = scan_projects(args.target, args.quiet, args.notify)
    if args.report:
        generate_report(projects)


if __name__ == "__main__":
    main()
