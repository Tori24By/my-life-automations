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
}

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
            "/api/list": lambda _: self._handle_list(),
            "/api/stats": lambda _: self._handle_stats(),
            "/api/history": lambda _: self._handle_history(),
            "/api/uptime": lambda _: self._handle_uptime(),
            "/api/report": self._handle_report,
        }
        handler = routes.get(parsed.path)
        if handler:
            try:
                handler(parsed)
            except Exception as e:
                self._json_response(500, {"error": str(e)})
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

            entry = {
                "name": name,
                "preset": preset,
                "returncode": result.returncode,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "elapsed_s": elapsed,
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
