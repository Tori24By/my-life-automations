"""Local server for the Painel Central dashboard.

Serves the dashboard HTML and provides API endpoints to run automations,
fetch system stats, and track execution history.
"""

import csv
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable
HISTORY_FILE = ROOT / "dashboard" / "run_history.json"
SERVER_START_TIME = time.time()

REPORT_FILES = {
    "duplicate-cleaner": "duplicate-cleaner/cleanup_report.md",
    "startup-optimizer": "startup-optimizer/startup_report.md",
    "process-sentinel": "process-sentinel/process_report.md",
    "battery-monitor": "battery-monitor/battery_report.md",
    "auto-backup": "auto-backup/backup_report.md",
    "wifi-monitor": "wifi-monitor/wifi_report.md",
    "large-file-hunter": "large-file-hunter/hunter_report.md",
    "windows-update-cleaner": "windows-update-cleaner/update_cleaner_report.md",
    "recycle-bin-manager": "recycle-bin-manager/recycle_bin_report.md",
    "ram-liberator": "ram-liberator/ram_report.md",
    "service-optimizer": "service-optimizer/service_report.md",
    "browser-memory-guard": "browser-memory-guard/browser_report.md",
    "pomodoro-timer": "pomodoro-timer/pomodoro_report.md",
    "study-tracker": "study-tracker/study_report.md",
    "git-stats": "git-stats/git_report.md",
    "project-health": "project-health/health_report.md",
    "anime-tracker": "anime-tracker/watchlist_report.md",
}

CATEGORIES = {
    "eficiencia": ["downloads-organizer", "duplicate-cleaner", "disk-space-sentinel", "cache-cleaner", "startup-optimizer"],
    "monitoramento": ["process-sentinel", "battery-monitor", "wifi-monitor"],
    "seguranca": ["auto-backup"],
    "disco": ["large-file-hunter", "windows-update-cleaner", "recycle-bin-manager"],
    "ram": ["ram-liberator", "service-optimizer", "browser-memory-guard"],
    "estudo": ["pomodoro-timer", "study-tracker"],
    "dev": ["git-stats", "project-health"],
    "passatempos": ["anime-tracker"],
}

APP_PATHS = {
    "Antigravity": r"C:\Users\vitor\AppData\Local\Programs\antigravity\Antigravity.exe",
    "Devin": r"C:\Users\vitor\AppData\Local\devin\cli\bin\devin.exe",
}

LIBRARY_PATH = Path(__file__).resolve().parent.parent.parent / "automation-library"
NOTES_FILE = ROOT / "dashboard" / "notes.json"
STUDY_LINKS_FILE = ROOT / "study-tracker" / "study_links.json"
POMODORO_STATE_FILE = ROOT / "dashboard" / "pomodoro_state.json"

AUTOMATIONS = {
    "downloads-organizer": {
        "script": "downloads-organizer/organizer.py",
        "args_presets": {
            "run": [], "dry-run": ["--dry-run"],
            "watch": ["--watch"], "undo": ["--undo"],
        },
    },
    "duplicate-cleaner": {
        "script": "duplicate-cleaner/cleaner.py",
        "args_presets": {
            "run": [], "dry-run": ["--dry-run"],
            "report": ["--report"], "purge": ["--purge"],
        },
    },
    "disk-space-sentinel": {
        "script": "disk-space-sentinel/sentinel.py",
        "args_presets": {
            "run": [], "dry-run": ["--dry-run"], "history": ["--history"],
        },
    },
    "cache-cleaner": {
        "script": "cache-cleaner/cleaner_cache.py",
        "args_presets": {
            "scan": ["--scan"], "run": [], "dry-run": ["--dry-run"],
        },
    },
    "startup-optimizer": {
        "script": "startup-optimizer/startup_optimizer.py",
        "args_presets": {"run": [], "report": ["--report"]},
    },
    "process-sentinel": {
        "script": "process-sentinel/process_sentinel.py",
        "args_presets": {"run": [], "report": ["--report"]},
    },
    "battery-monitor": {
        "script": "battery-monitor/battery_monitor.py",
        "args_presets": {
            "run": [], "report": ["--report"], "history": ["--history"],
        },
    },
    "auto-backup": {
        "script": "auto-backup/auto_backup.py",
        "args_presets": {
            "run": [], "dry-run": ["--dry-run"], "report": ["--report"],
        },
    },
    "wifi-monitor": {
        "script": "wifi-monitor/wifi_monitor.py",
        "args_presets": {
            "run": [], "report": ["--report"], "history": ["--history"],
        },
    },
    "large-file-hunter": {
        "script": "large-file-hunter/hunter.py",
        "args_presets": {
            "run": [], "report": ["--report"],
        },
    },
    "windows-update-cleaner": {
        "script": "windows-update-cleaner/update_cleaner.py",
        "args_presets": {
            "scan": ["--scan"], "run": [], "dry-run": ["--dry-run"], "report": ["--report"],
        },
    },
    "recycle-bin-manager": {
        "script": "recycle-bin-manager/recycle_bin.py",
        "args_presets": {
            "scan": ["--scan"], "empty": ["--empty"], "dry-run": ["--scan", "--dry-run"], "report": ["--report"],
        },
    },
    "ram-liberator": {
        "script": "ram-liberator/ram_liberator.py",
        "args_presets": {
            "run": [], "flush": ["--flush"], "report": ["--report"],
        },
    },
    "service-optimizer": {
        "script": "service-optimizer/service_optimizer.py",
        "args_presets": {
            "run": [], "report": ["--report"],
        },
    },
    "browser-memory-guard": {
        "script": "browser-memory-guard/browser_guard.py",
        "args_presets": {
            "run": [], "report": ["--report"],
        },
    },
    "run-all": {
        "script": "run_all.py",
        "args_presets": {"run": [], "dry-run": ["--dry-run"]},
    },
    "pomodoro-timer": {
        "script": "pomodoro-timer/pomodoro.py",
        "args_presets": {
            "run": ["--dry-run", "--cycles", "1"],
            "history": ["--history"],
            "report": ["--report"],
        },
    },
    "study-tracker": {
        "script": "study-tracker/tracker.py",
        "args_presets": {
            "run": ["--summary"],
            "subjects": ["--subjects"],
            "report": ["--report"],
        },
    },
    "git-stats": {
        "script": "git-stats/git_stats.py",
        "args_presets": {
            "run": ["--target", str(ROOT), "--quiet"],
            "report": ["--target", str(ROOT), "--report"],
        },
    },
    "project-health": {
        "script": "project-health/health_check.py",
        "args_presets": {
            "run": [],
            "report": ["--report"],
        },
    },
    "anime-tracker": {
        "script": "anime-tracker/anime_tracker.py",
        "args_presets": {
            "run": ["--list"],
            "report": ["--report"],
        },
    },
}


def _load_history():
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return []


def _save_history(history):
    HISTORY_FILE.write_text(
        json.dumps(history[-100:], ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


def _get_system_stats():
    stats = {}

    # Disk
    try:
        usage = shutil.disk_usage("C:\\")
        stats["disk"] = {
            "total_gb": round(usage.total / (1024**3), 1),
            "used_gb": round(usage.used / (1024**3), 1),
            "free_gb": round(usage.free / (1024**3), 1),
            "percent": round(usage.used / usage.total * 100, 1),
        }
    except Exception:
        stats["disk"] = None

    # CPU & RAM via psutil
    try:
        import psutil
        stats["cpu"] = {"percent": psutil.cpu_percent(interval=0.5)}
        mem = psutil.virtual_memory()
        stats["ram"] = {
            "total_gb": round(mem.total / (1024**3), 1),
            "used_gb": round(mem.used / (1024**3), 1),
            "percent": mem.percent,
        }
    except ImportError:
        stats["cpu"] = None
        stats["ram"] = None

    # Battery via psutil
    try:
        import psutil
        bat = psutil.sensors_battery()
        if bat:
            stats["battery"] = {
                "percent": round(bat.percent, 1),
                "plugged": bat.power_plugged,
                "secs_left": bat.secsleft if bat.secsleft > 0 else None,
            }
        else:
            stats["battery"] = None
    except (ImportError, AttributeError):
        stats["battery"] = None

    # Downloads folder file count
    try:
        dl = Path.home() / "Downloads"
        files = [f for f in dl.iterdir() if f.is_file()]
        stats["downloads"] = {"file_count": len(files)}
    except Exception:
        stats["downloads"] = {"file_count": 0}

    # WiFi signal
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True, text=True, timeout=5,
        )
        output = result.stdout
        import re
        signal_match = re.search(r"[Ss]in(?:al|gnal)\s*:\s*(\d+)", output)
        ssid_match = re.search(r"SSID\s*:\s*(.+)", output)
        if signal_match:
            stats["wifi"] = {
                "signal": int(signal_match.group(1)),
                "ssid": ssid_match.group(1).strip() if ssid_match else "WiFi",
            }
        else:
            stats["wifi"] = None
    except Exception:
        stats["wifi"] = None

    # Disk history trend
    try:
        hist_csv = ROOT / "disk-space-sentinel" / "disk_history.csv"
        if hist_csv.exists():
            rows = []
            with open(hist_csv, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    rows.append(row)
            stats["disk_trend"] = rows[-10:]
        else:
            stats["disk_trend"] = []
    except Exception:
        stats["disk_trend"] = []

    return stats


class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "dashboard"), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        routes = {
            "/api/run": self._handle_run,
            "/api/run-category": self._handle_run_category,
            "/api/list": lambda _: self._handle_list(),
            "/api/stats": lambda _: self._handle_stats(),
            "/api/history": lambda _: self._handle_history(),
            "/api/uptime": lambda _: self._handle_uptime(),
            "/api/report": self._handle_report,
            "/api/catalog": lambda _: self._handle_catalog(),
            "/api/notes": lambda _: self._handle_notes_get(),
            "/api/study-links": lambda _: self._handle_study_links(),
            "/api/pomodoro-state": lambda _: self._handle_pomodoro_get(),
            "/api/launch": self._handle_launch,
        }
        handler = routes.get(parsed.path)
        if handler:
            try:
                handler(parsed)
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                pass
            except Exception as e:
                try:
                    self._json_response(500, {"error": str(e)})
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    pass
        else:
            super().do_GET()

    def _handle_run(self, parsed):
        params = parse_qs(parsed.query)
        name = params.get("name", [None])[0]
        preset = params.get("preset", ["run"])[0]

        if name not in AUTOMATIONS:
            self._json_response(400, {"error": f"Unknown automation: {name}"})
            return

        auto = AUTOMATIONS[name]
        script = ROOT / auto["script"]

        if not script.exists():
            self._json_response(404, {"error": f"Script not found: {auto['script']}"})
            return

        args = auto["args_presets"].get(preset, [])
        cmd = [PYTHON, str(script)] + args

        start_time = time.time()
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True,
                timeout=120, cwd=str(ROOT),
            )
            elapsed = round(time.time() - start_time, 2)

            out_text = (result.stdout or result.stderr or "").strip()
            entry = {
                "name": name,
                "preset": preset,
                "returncode": result.returncode,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "duration": elapsed,
                "output": out_text[-2000:] if len(out_text) > 2000 else out_text,
            }
            history = _load_history()
            history.append(entry)
            _save_history(history)

            self._json_response(200, {
                **entry,
                "stdout": result.stdout[-4000:] if len(result.stdout) > 4000 else result.stdout,
                "stderr": result.stderr[-1500:] if len(result.stderr) > 1500 else result.stderr,
            })
        except subprocess.TimeoutExpired:
            self._json_response(504, {"error": "Timeout: automation took longer than 120s"})
        except Exception as e:
            self._json_response(500, {"error": str(e)})

    def _handle_list(self):
        data = {}
        for name, auto in AUTOMATIONS.items():
            data[name] = {
                "script": auto["script"],
                "presets": list(auto["args_presets"].keys()),
            }
        self._json_response(200, data)

    def _handle_stats(self):
        self._json_response(200, _get_system_stats())

    def _handle_history(self):
        self._json_response(200, _load_history())

    def _handle_report(self, parsed):
        params = parse_qs(parsed.query)
        name = params.get("name", [None])[0]
        if name not in REPORT_FILES:
            self._json_response(400, {"error": f"No report for: {name}"})
            return
        report_path = ROOT / REPORT_FILES[name]
        if not report_path.exists():
            self._json_response(404, {
                "error": "Relatorio nao encontrado. Execute a automacao com --report primeiro.",
                "exists": False,
            })
            return
        content = report_path.read_text(encoding="utf-8")
        stat = report_path.stat()
        self._json_response(200, {
            "name": name,
            "content": content,
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            "size_bytes": stat.st_size,
            "exists": True,
        })

    def _handle_run_category(self, parsed):
        params = parse_qs(parsed.query)
        cat_id = params.get("category", [None])[0]
        if cat_id not in CATEGORIES:
            self._json_response(400, {"error": f"Unknown category: {cat_id}"})
            return
        results = []
        for name in CATEGORIES[cat_id]:
            if name not in AUTOMATIONS:
                continue
            auto = AUTOMATIONS[name]
            script = ROOT / auto["script"]
            if not script.exists():
                results.append({"name": name, "returncode": -1, "error": "Script not found"})
                continue
            preset = "report" if "report" in auto["args_presets"] else "run"
            args = auto["args_presets"].get(preset, [])
            cmd = [PYTHON, str(script)] + args
            start_time = time.time()
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=str(ROOT))
                elapsed = round(time.time() - start_time, 2)
                entry = {
                    "name": name, "preset": preset,
                    "returncode": result.returncode,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "elapsed_s": elapsed,
                }
                history = _load_history()
                history.append(entry)
                _save_history(history)
                results.append({**entry, "stdout_tail": (result.stdout or "")[-500:]})
            except subprocess.TimeoutExpired:
                results.append({"name": name, "returncode": -1, "error": "Timeout"})
            except Exception as e:
                results.append({"name": name, "returncode": -1, "error": str(e)})
        ok = sum(1 for r in results if r.get("returncode") == 0)
        self._json_response(200, {
            "category": cat_id,
            "total": len(results),
            "success": ok,
            "failed": len(results) - ok,
            "results": results,
        })

    def _handle_catalog(self):
        catalog_file = LIBRARY_PATH / "catalogo.json"
        if catalog_file.exists():
            data = json.loads(catalog_file.read_text(encoding="utf-8"))
            self._json_response(200, data)
        else:
            self._json_response(404, {"error": "Catalogo nao encontrado"})

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            data = {}
        post_routes = {
            "/api/notes": self._handle_notes_save,
            "/api/pomodoro-state": self._handle_pomodoro_save,
        }
        handler = post_routes.get(parsed.path)
        if handler:
            try:
                handler(data)
            except Exception as e:
                self._json_response(500, {"error": str(e)})
        else:
            self._json_response(404, {"error": "Not found"})

    def _handle_notes_get(self):
        if NOTES_FILE.exists():
            data = json.loads(NOTES_FILE.read_text(encoding="utf-8"))
        else:
            data = []
        self._json_response(200, data)

    def _handle_notes_save(self, data):
        NOTES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        self._json_response(200, {"ok": True})

    def _handle_study_links(self):
        if STUDY_LINKS_FILE.exists():
            data = json.loads(STUDY_LINKS_FILE.read_text(encoding="utf-8"))
        else:
            data = {}
        self._json_response(200, data)

    def _handle_pomodoro_get(self):
        if POMODORO_STATE_FILE.exists():
            data = json.loads(POMODORO_STATE_FILE.read_text(encoding="utf-8"))
        else:
            data = {"sessions": [], "total_minutes": 0}
        self._json_response(200, data)

    def _handle_pomodoro_save(self, data):
        POMODORO_STATE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        self._json_response(200, {"ok": True})

    def _handle_launch(self, parsed):
        params = parse_qs(parsed.query)
        app = params.get("app", [None])[0]
        if not app:
            self._json_response(400, {"error": "Missing app parameter"})
            return
        try:
            if app.startswith("explorer "):
                subprocess.Popen(["explorer", app[9:]])
            elif app in APP_PATHS:
                os.startfile(APP_PATHS[app])
            else:
                os.startfile(app)
            self._json_response(200, {"ok": True, "app": app})
        except (OSError, FileNotFoundError):
            self._json_response(404, {"error": f"Could not launch: {app}"})

    def _handle_uptime(self):
        elapsed = int(time.time() - SERVER_START_TIME)
        h, rem = divmod(elapsed, 3600)
        m, s = divmod(rem, 60)
        self._json_response(200, {
            "seconds": elapsed,
            "formatted": f"{h}h {m:02d}m" if h else f"{m}m {s:02d}s",
        })

    def _json_response(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=7777)
    cli = parser.parse_args()

    server = http.server.HTTPServer(("127.0.0.1", cli.port), DashboardHandler)
    url = f"http://127.0.0.1:{cli.port}"
    print(f"Painel Central rodando em {url}")
    if not cli.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
        server.server_close()


if __name__ == "__main__":
    main()
