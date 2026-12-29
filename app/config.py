"""Local preferences: the configured `.numbers`/`.xlsx` path and small
view-state (last tab, last period granularity), persisted as a JSON file
outside the `.app` bundle.

Default location, by system:

- macOS: `~/Library/Application Support/Linnie Finances/config.json`
- Windows: `%APPDATA%\\Linnie Finances\\config.json`
- Linux: `~/.config/Linnie Finances/config.json` (or `$XDG_CONFIG_HOME`)

Tests can redirect this to a scratch directory via the
`LINNIE_FINANCES_CONFIG_DIR` environment variable so nothing ever touches
a real user's actual preferences file.

Writes go to a temp file, then `os.replace()`, so a crash or a concurrent read mid-write can never
leave a half-written, corrupt config.json behind.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Optional

from .excel_parser import SUPPORTED_EXTENSIONS

APP_SUPPORT_DIR_NAME = "Linnie Finances"
CONFIG_FILE_NAME = "config.json"

DEFAULT_CONFIG = {
    "numbers_path": None,
    "display_name": None,
    "last_tab": "dashboard",
    "last_period_type": "week",
}


def config_dir() -> Path:
    override = os.environ.get("LINNIE_FINANCES_CONFIG_DIR")
    if override:
        return Path(override)
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_SUPPORT_DIR_NAME


def config_path() -> Path:
    return config_dir() / CONFIG_FILE_NAME


def load_config() -> dict:
    """Read the persisted config, falling back to defaults if the file is
    missing, unreadable, or corrupt - never raises.
    """
    path = config_path()
    if not path.exists():
        return dict(DEFAULT_CONFIG)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return dict(DEFAULT_CONFIG)
    if not isinstance(data, dict):
        return dict(DEFAULT_CONFIG)
    merged = dict(DEFAULT_CONFIG)
    for key in DEFAULT_CONFIG:
        if key in data:
            merged[key] = data[key]
    return merged


def save_config(**updates) -> dict:
    """Merge `updates` into the persisted config and write it back
    atomically (temp file + os.replace), returning the new full config.
    """
    config = load_config()
    for key, value in updates.items():
        if key in DEFAULT_CONFIG:
            config[key] = value

    directory = config_dir()
    directory.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(dir=str(directory), suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
        os.replace(tmp_name, config_path())
    finally:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)

    return config


def is_configured(config: Optional[dict] = None) -> bool:
    """True if `config`'s numbers_path points at a real, readable file of
    a supported extension. Never raises - an unreadable/missing path just
    means "not configured", which sends the user back to setup rather than
    crashing.
    """
    if config is None:
        config = load_config()
    path = config.get("numbers_path")
    if not path:
        return False
    try:
        p = Path(path)
        return p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    except (OSError, ValueError):
        return False
