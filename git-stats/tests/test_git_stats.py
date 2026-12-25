import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import git_stats


def test_find_repos(tmp_path):
    (tmp_path / "repo1" / ".git").mkdir(parents=True)
    (tmp_path / "repo2" / ".git").mkdir(parents=True)
    (tmp_path / "not-a-repo").mkdir()
    repos = git_stats.find_repos(tmp_path)
    names = [r.name for r in repos]
    assert "repo1" in names
    assert "repo2" in names
    assert "not-a-repo" not in names


def test_analyze_repo_nonexistent(tmp_path):
    result = git_stats.analyze_repo(tmp_path / "fake")
    assert result["commits"] == 0


def test_generate_report(tmp_path):
    git_stats.REPORT_FILE = tmp_path / "report.md"
    results = [{"name": "test-repo", "path": "/tmp/test", "branch": "main", "commits": 42,
                "last_commit": "2024-01-01", "last_message": "init", "authors": [],
                "dirty_files": 2, "languages": {".py": 10, ".js": 5}}]
    git_stats.generate_report(results)
    content = git_stats.REPORT_FILE.read_text()
    assert "test-repo" in content
    assert "42" in content


def test_run_git_timeout(tmp_path):
    result = git_stats.run_git(["status"], tmp_path)
    assert result == ""
