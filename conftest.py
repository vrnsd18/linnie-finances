"""Ensure the repo root is importable (for the `app` and `scripts` packages)
regardless of where pytest is invoked from, and keep every test's local
preferences file confined to a scratch directory instead of touching a
real user's `~/Library/Application Support/Linnie Finances/config.json`.
"""

import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture(autouse=True)
def isolated_config_dir(tmp_path, monkeypatch):
    config_dir = tmp_path / "app_support"
    monkeypatch.setenv("LINNIE_FINANCES_CONFIG_DIR", str(config_dir))
    yield config_dir
