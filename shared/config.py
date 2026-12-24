import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib  # type: ignore[no-redef]

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = REPO_ROOT / "config.toml"

_DEFAULT = {
    "general": {
        "user_tag": "Vitória",
        "downloads_folder": str(Path.home() / "Downloads"),
        "notify_on_empty": False,
    },
    "organizer": {
        "dry_run": False,
    },
    "cleaner": {
        "orphan_days": 3,
        "dry_run": False,
    },
    "sentinel": {
        "drive": "C:/",
        "min_free_pct": 15.0,
        "top_n": 5,
        "top_files": 10,
    },
}


def load_config() -> dict:
    if CONFIG_FILE.exists():
        with CONFIG_FILE.open("rb") as f:
            user_cfg = tomllib.load(f)
    else:
        user_cfg = {}

    merged = {}
    for section, defaults in _DEFAULT.items():
        merged[section] = {**defaults, **user_cfg.get(section, {})}

    return merged
