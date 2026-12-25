"""Local server for the Painel Central dashboard.

Serves the dashboard HTML and provides API endpoints to run automations.
"""

import http.server
import json
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable

AUTOMATIONS = {
    "downloads-organizer": {
        "script": "downloads-organizer/organizer.py",
        "args_presets": {
            "run": [],
            "dry-run": ["--dry-run"],
            "watch": ["--watch"],
            "undo": ["--undo"],
        },
    },
    "duplicate-cleaner": {
        "script": "duplicate-cleaner/cleaner.py",
        "args_presets": {
            "run": [],
            "dry-run": ["--dry-run"],
            "report": ["--report"],
            "purge": ["--purge"],
        },
    },
    "disk-space-sentinel": {
        "script": "disk-space-sentinel/sentinel.py",
        "args_presets": {
            "run": [],
            "dry-run": ["--dry-run"],
            "history": ["--history"],
        },
    },
    "cache-cleaner": {
        "script": "cache-cleaner/cleaner_cache.py",
        "args_presets": {
            "scan": ["--scan"],
            "run": [],
            "dry-run": ["--dry-run"],
        },
    },
    "startup-optimizer": {
        "script": "startup-optimizer/startup_optimizer.py",
        "args_presets": {
            "run": [],
            "report": ["--report"],
        },
    },
    "process-sentinel": {
        "script": "process-sentinel/process_sentinel.py",
        "args_presets": {
            "run": [],
            "report": ["--report"],
        },
    },
    "battery-monitor": {
        "script": "battery-monitor/battery_monitor.py",
        "args_presets": {
            "run": [],
            "report": ["--report"],
            "history": ["--history"],
        },
    },
    "auto-backup": {
        "script": "auto-backup/auto_backup.py",
        "args_presets": {
            "run": [],
            "dry-run": ["--dry-run"],
            "report": ["--report"],
        },
    },
    "wifi-monitor": {
        "script": "wifi-monitor/wifi_monitor.py",
        "args_presets": {
            "run": [],
            "report": ["--report"],
            "history": ["--history"],
        },
    },
    "run-all": {
        "script": "run_all.py",
        "args_presets": {
            "run": [],
            "dry-run": ["--dry-run"],
        },
    },
}


class DashboardHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "dashboard"), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/run":
            self._handle_run(parsed)
        elif parsed.path == "/api/list":
            self._handle_list()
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

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                cwd=str(ROOT),
            )
            self._json_response(200, {
                "name": name,
                "preset": preset,
                "returncode": result.returncode,
                "stdout": result.stdout[-3000:] if len(result.stdout) > 3000 else result.stdout,
                "stderr": result.stderr[-1000:] if len(result.stderr) > 1000 else result.stderr,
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

    def _json_response(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=7777)
    args = parser.parse_args()

    server = http.server.HTTPServer(("127.0.0.1", args.port), DashboardHandler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Painel Central rodando em {url}")
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
        server.server_close()


if __name__ == "__main__":
    main()
