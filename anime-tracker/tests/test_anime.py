import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import anime_tracker


def test_add_item(tmp_path):
    anime_tracker.WATCHLIST_FILE = tmp_path / "watchlist.json"
    entry = anime_tracker.add_item("Attack on Titan", "anime", 25, quiet=True)
    assert entry["title"] == "Attack on Titan"
    assert entry["status"] == "planejado"


def test_update_progress(tmp_path):
    anime_tracker.WATCHLIST_FILE = tmp_path / "watchlist.json"
    anime_tracker.add_item("Naruto", "anime", 220, quiet=True)
    result = anime_tracker.update_progress("Naruto", 50, quiet=True)
    assert result["current_episode"] == 50
    assert result["status"] == "assistindo"


def test_complete_on_progress(tmp_path):
    anime_tracker.WATCHLIST_FILE = tmp_path / "watchlist.json"
    anime_tracker.add_item("Short Anime", "anime", 12, quiet=True)
    result = anime_tracker.update_progress("Short Anime", 12, quiet=True)
    assert result["status"] == "completo"


def test_set_rating(tmp_path):
    anime_tracker.WATCHLIST_FILE = tmp_path / "watchlist.json"
    anime_tracker.add_item("AHS", "serie", quiet=True)
    result = anime_tracker.set_rating("AHS", 9, quiet=True)
    assert result["rating"] == 9


def test_generate_report(tmp_path):
    anime_tracker.WATCHLIST_FILE = tmp_path / "watchlist.json"
    anime_tracker.REPORT_FILE = tmp_path / "report.md"
    anime_tracker.add_item("Test Anime", "anime", 24, quiet=True)
    anime_tracker.set_rating("Test Anime", 8, quiet=True)
    anime_tracker.generate_report()
    content = anime_tracker.REPORT_FILE.read_text()
    assert "Test Anime" in content


def test_show_list(tmp_path):
    anime_tracker.WATCHLIST_FILE = tmp_path / "watchlist.json"
    anime_tracker.add_item("A", "anime", quiet=True)
    anime_tracker.add_item("B", "dorama", quiet=True)
    items = anime_tracker.show_list(category="dorama", quiet=True)
    assert len(items) == 1
    assert items[0]["title"] == "B"
