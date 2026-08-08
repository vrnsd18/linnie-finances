"""Tests for app/config.py's local-preferences persistence.

`conftest.py`'s autouse `isolated_config_dir` fixture redirects
`LINNIE_FINANCES_CONFIG_DIR` to a scratch directory for every test in
this suite, so none of this ever touches a real
`~/Library/Application Support/Linnie Finances/config.json`.
"""

import json

from app.config import DEFAULT_CONFIG, config_path, is_configured, load_config, save_config


def test_load_config_returns_defaults_when_no_file_exists():
    assert load_config() == DEFAULT_CONFIG


def test_save_and_reload_round_trips():
    save_config(numbers_path="/tmp/whatever.numbers", display_name="Varun")

    config = load_config()
    assert config["numbers_path"] == "/tmp/whatever.numbers"
    assert config["display_name"] == "Varun"
    # untouched keys keep their defaults
    assert config["last_tab"] == "dashboard"


def test_save_config_merges_rather_than_overwrites(tmp_path):
    save_config(numbers_path=str(tmp_path / "a.numbers"))
    save_config(last_tab="ledger")

    config = load_config()
    assert config["numbers_path"] == str(tmp_path / "a.numbers")
    assert config["last_tab"] == "ledger"


def test_save_config_ignores_unknown_keys():
    save_config(numbers_path="/tmp/x.numbers", not_a_real_field="oops")
    config = load_config()
    assert "not_a_real_field" not in config


def test_load_config_falls_back_to_defaults_on_corrupt_json():
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not valid json", encoding="utf-8")

    assert load_config() == DEFAULT_CONFIG


def test_load_config_falls_back_to_defaults_when_file_is_not_a_dict():
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")

    assert load_config() == DEFAULT_CONFIG


def test_save_writes_valid_json_atomically():
    save_config(numbers_path="/tmp/x.numbers")
    path = config_path()
    assert path.exists()
    with open(path) as f:
        data = json.load(f)
    assert data["numbers_path"] == "/tmp/x.numbers"
    # no leftover temp file
    assert not list(path.parent.glob("*.tmp"))


class TestIsConfigured:
    def test_no_path_is_not_configured(self):
        assert is_configured({"numbers_path": None}) is False

    def test_nonexistent_path_is_not_configured(self):
        assert is_configured({"numbers_path": "/does/not/exist.numbers"}) is False

    def test_wrong_extension_is_not_configured(self, tmp_path):
        f = tmp_path / "notes.txt"
        f.write_text("hi")
        assert is_configured({"numbers_path": str(f)}) is False

    def test_real_numbers_file_is_configured(self, tmp_path):
        f = tmp_path / "spending.numbers"
        f.write_bytes(b"placeholder")
        assert is_configured({"numbers_path": str(f)}) is True

    def test_real_xlsx_file_is_configured(self, tmp_path):
        f = tmp_path / "spending.xlsx"
        f.write_bytes(b"placeholder")
        assert is_configured({"numbers_path": str(f)}) is True

    def test_defaults_to_loading_current_config_when_none_given(self, tmp_path):
        f = tmp_path / "spending.numbers"
        f.write_bytes(b"placeholder")
        save_config(numbers_path=str(f))
        assert is_configured() is True
