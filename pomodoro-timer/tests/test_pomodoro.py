import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pomodoro


def test_format_duration():
    assert pomodoro.format_duration(0) == "0m 00s"
    assert pomodoro.format_duration(90) == "1m 30s"
    assert pomodoro.format_duration(3661) == "1h 01m"


def test_dry_run():
    sessions = pomodoro.run_pomodoro(work_min=25, break_min=5, cycles=2, subject="Test", quiet=True, dry_run=True)
    assert len(sessions) == 2
    assert all(s["completed"] for s in sessions)
    assert all(s["subject"] == "Test" for s in sessions)


def test_save_history(tmp_path):
    pomodoro.HISTORY_CSV = tmp_path / "hist.csv"
    sessions = [{"timestamp": "2024-01-01T10:00:00", "cycle": 1, "subject": "Math", "work_min": 25, "break_min": 5, "completed": True}]
    pomodoro.save_history(sessions)
    assert pomodoro.HISTORY_CSV.exists()
    content = pomodoro.HISTORY_CSV.read_text()
    assert "Math" in content


def test_generate_report(tmp_path):
    pomodoro.HISTORY_CSV = tmp_path / "hist.csv"
    pomodoro.REPORT_FILE = tmp_path / "report.md"
    pomodoro.HISTORY_CSV.write_text("timestamp,cycle,subject,work_min,break_min,completed\n2024-01-01T10:00:00,1,Math,25,5,True\n")
    pomodoro.generate_report()
    assert pomodoro.REPORT_FILE.exists()
    content = pomodoro.REPORT_FILE.read_text()
    assert "Math" in content
    assert "Relatorio Pomodoro" in content
