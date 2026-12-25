import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tracker


def test_format_duration():
    assert tracker.format_duration(30) == "30min"
    assert tracker.format_duration(90) == "1h 30m"


def test_log_session(tmp_path):
    tracker.SESSIONS_CSV = tmp_path / "sessions.csv"
    entry = tracker.log_session("Math", 45, "Chapter 3", quiet=True)
    assert entry["subject"] == "Math"
    assert tracker.SESSIONS_CSV.exists()


def test_show_summary(tmp_path):
    tracker.SESSIONS_CSV = tmp_path / "sessions.csv"
    tracker.SESSIONS_CSV.write_text("timestamp,subject,minutes,notes\n2024-01-01T10:00:00,Math,30,\n2024-01-01T11:00:00,Math,45,\n")
    result = tracker.show_summary(quiet=True)
    assert "Math" in result
    assert result["Math"] == 75


def test_generate_report(tmp_path):
    tracker.SESSIONS_CSV = tmp_path / "sessions.csv"
    tracker.REPORT_FILE = tmp_path / "report.md"
    tracker.SESSIONS_CSV.write_text("timestamp,subject,minutes,notes\n2024-01-01T10:00:00,Redes,60,aula\n")
    tracker.generate_report()
    assert tracker.REPORT_FILE.exists()
    assert "Redes" in tracker.REPORT_FILE.read_text()


def test_subjects():
    assert "redes" in tracker.SUBJECTS
    assert "prog" in tracker.SUBJECTS
