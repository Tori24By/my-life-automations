"""Git Stats — analyze git repositories for commit stats and activity."""

import argparse
import logging
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG_FILE = HERE / "git_stats.log"
REPORT_FILE = HERE / "git_report.md"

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


def run_git(args, cwd):
    try:
        result = subprocess.run(
            ["git"] + args,
            capture_output=True, text=True, timeout=30, cwd=str(cwd),
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except (subprocess.TimeoutExpired, FileNotFoundError, NotADirectoryError, OSError):
        return ""


def find_repos(base_path, max_depth=3):
    repos = []
    base = Path(base_path)
    for root, dirs, files in os.walk(base):
        depth = len(Path(root).relative_to(base).parts)
        if depth > max_depth:
            dirs.clear()
            continue
        if ".git" in dirs:
            repos.append(Path(root))
            dirs.remove(".git")
    return repos


def analyze_repo(repo_path):
    name = repo_path.name
    branch = run_git(["branch", "--show-current"], repo_path) or "unknown"
    commit_count = run_git(["rev-list", "--count", "HEAD"], repo_path)
    last_commit = run_git(["log", "-1", "--format=%ci"], repo_path)
    last_msg = run_git(["log", "-1", "--format=%s"], repo_path)
    authors_raw = run_git(["shortlog", "-sn", "--all"], repo_path)

    authors = []
    for line in authors_raw.split("\n"):
        line = line.strip()
        if line:
            parts = line.split("\t", 1)
            if len(parts) == 2:
                authors.append({"commits": int(parts[0].strip()), "name": parts[1].strip()})

    status = run_git(["status", "--porcelain"], repo_path)
    dirty_count = len([l for l in status.split("\n") if l.strip()])

    languages = {}
    ls_output = run_git(["ls-files"], repo_path)
    for f in ls_output.split("\n"):
        ext = Path(f).suffix.lower()
        if ext:
            languages[ext] = languages.get(ext, 0) + 1

    return {
        "name": name,
        "path": str(repo_path),
        "branch": branch,
        "commits": int(commit_count) if commit_count else 0,
        "last_commit": last_commit,
        "last_message": last_msg,
        "authors": authors,
        "dirty_files": dirty_count,
        "languages": dict(sorted(languages.items(), key=lambda x: -x[1])[:8]),
    }


def scan_repos(base_path, quiet=False, do_notify=False):
    repos = find_repos(base_path)
    if not quiet:
        log.info(f"Encontrados {len(repos)} repositorios em {base_path}")

    results = []
    for repo in repos:
        info = analyze_repo(repo)
        results.append(info)
        if not quiet:
            dirty = f" ({info['dirty_files']} alteracoes)" if info["dirty_files"] else ""
            log.info(f"  {info['name']:30s} {info['commits']:>5} commits  [{info['branch']}]{dirty}")

    if do_notify:
        notify("Git Stats completo!", f"{len(results)} repos analisados", tag="git-stats")
    return results


def generate_report(results):
    lines = [
        "# Relatorio Git Stats",
        "",
        f"**Gerado em:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        f"## Resumo",
        "",
        f"- **Repositorios:** {len(results)}",
        f"- **Total de commits:** {sum(r['commits'] for r in results)}",
        f"- **Com alteracoes pendentes:** {sum(1 for r in results if r['dirty_files'])}",
        "",
        "## Repositorios",
        "",
        "| Repo | Branch | Commits | Dirty | Ultimo Commit |",
        "|------|--------|---------|-------|---------------|",
    ]
    for r in sorted(results, key=lambda x: -x["commits"]):
        last = r["last_commit"][:10] if r["last_commit"] else "N/A"
        lines.append(f"| {r['name']} | {r['branch']} | {r['commits']} | {r['dirty_files']} | {last} |")

    for r in sorted(results, key=lambda x: -x["commits"])[:5]:
        lines.extend([
            "",
            f"### {r['name']}",
            "",
            f"- **Path:** `{r['path']}`",
            f"- **Ultimo commit:** {r['last_message']}",
            f"- **Linguagens:** {', '.join(f'{k} ({v})' for k, v in list(r['languages'].items())[:5])}",
        ])

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    log.info(f"Relatorio salvo em {REPORT_FILE}")


def main():
    p = argparse.ArgumentParser(description="Git Repository Stats")
    p.add_argument("--target", default=str(Path.home()), help="Pasta raiz para buscar repos")
    p.add_argument("--depth", type=int, default=3, help="Profundidade maxima de busca")
    p.add_argument("--report", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--notify", action="store_true")
    args = p.parse_args()

    results = scan_repos(args.target, args.quiet, args.notify)
    if args.report:
        generate_report(results)


if __name__ == "__main__":
    main()
