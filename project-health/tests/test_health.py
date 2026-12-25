import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import health_check


def test_check_project(tmp_path):
    proj = tmp_path / "my-project"
    proj.mkdir()
    (proj / "README.md").write_text("# Hello")
    (proj / ".gitignore").write_text("*.pyc")
    (proj / "tests").mkdir()
    result = health_check.check_project(proj)
    assert result["exists"]
    assert result["score"] > 0
    assert result["has_tests"]


def test_check_nonexistent(tmp_path):
    result = health_check.check_project(tmp_path / "nope")
    assert not result["exists"]
    assert result["score"] == 0


def test_generate_report(tmp_path):
    health_check.REPORT_FILE = tmp_path / "report.md"
    projects = [{"name": "demo", "path": "/tmp", "exists": True, "score": 70,
                 "checks": [{"item": "README.md", "desc": "Docs", "ok": True}],
                 "py_files": 5, "total_lines": 200, "has_tests": True}]
    health_check.generate_report(projects)
    content = health_check.REPORT_FILE.read_text()
    assert "demo" in content
    assert "70%" in content


def test_scan_projects(tmp_path):
    (tmp_path / "proj1").mkdir()
    (tmp_path / "proj1" / "main.py").write_text("print(1)")
    (tmp_path / "proj2").mkdir()
    results = health_check.scan_projects(tmp_path, quiet=True)
    assert len(results) == 2
