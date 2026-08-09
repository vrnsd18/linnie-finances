"""Tests for app/cache.py's mtime-gated parse cache (hard requirement 5:
only re-parse when the configured file has actually changed on disk)."""

import os
import time

import pytest

from app.cache import WorkbookCache
from app.excel_parser import ExcelParseError
from scripts.generate_sample_data import build_workbook


def _write(path, seed, weeks=2):
    build_workbook(seed=seed, weeks=weeks).save(path)


def test_reparses_on_first_call(tmp_path):
    path = tmp_path / "spending.xlsx"
    _write(path, seed=1)

    cache = WorkbookCache()
    result = cache.get(str(path))
    assert result.has_transactions


def test_does_not_reparse_when_mtime_is_unchanged(tmp_path, monkeypatch):
    path = tmp_path / "spending.xlsx"
    _write(path, seed=1)

    calls = []
    import app.cache as cache_module

    real_parse = cache_module.parse_workbook

    def counting_parse(*args, **kwargs):
        calls.append(1)
        return real_parse(*args, **kwargs)

    monkeypatch.setattr(cache_module, "parse_workbook", counting_parse)

    cache = WorkbookCache()
    cache.get(str(path))
    cache.get(str(path))
    cache.get(str(path))

    assert len(calls) == 1


def test_reparses_when_mtime_changes(tmp_path, monkeypatch):
    path = tmp_path / "spending.xlsx"
    _write(path, seed=1, weeks=1)

    calls = []
    import app.cache as cache_module

    real_parse = cache_module.parse_workbook

    def counting_parse(*args, **kwargs):
        calls.append(1)
        return real_parse(*args, **kwargs)

    monkeypatch.setattr(cache_module, "parse_workbook", counting_parse)

    cache = WorkbookCache()
    cache.get(str(path))

    # Force a distinctly different mtime (filesystem mtime resolution can
    # be coarse) and rewrite with different data.
    new_mtime = os.path.getmtime(path) + 5
    _write(path, seed=2, weeks=3)
    os.utime(path, (new_mtime, new_mtime))

    cache.get(str(path))

    assert len(calls) == 2


def test_invalidate_forces_reparse_regardless_of_mtime(tmp_path, monkeypatch):
    path = tmp_path / "spending.xlsx"
    _write(path, seed=1)

    calls = []
    import app.cache as cache_module

    real_parse = cache_module.parse_workbook

    def counting_parse(*args, **kwargs):
        calls.append(1)
        return real_parse(*args, **kwargs)

    monkeypatch.setattr(cache_module, "parse_workbook", counting_parse)

    cache = WorkbookCache()
    cache.get(str(path))
    cache.invalidate()
    cache.get(str(path))

    assert len(calls) == 2


def test_missing_file_raises_oserror(tmp_path):
    cache = WorkbookCache()
    with pytest.raises(OSError):
        cache.get(str(tmp_path / "does_not_exist.xlsx"))


def test_switching_paths_reparses(tmp_path):
    path_a = tmp_path / "a.xlsx"
    path_b = tmp_path / "b.xlsx"
    _write(path_a, seed=1)
    _write(path_b, seed=2)

    cache = WorkbookCache()
    result_a = cache.get(str(path_a))
    result_b = cache.get(str(path_b))
    result_a_again = cache.get(str(path_a))

    assert result_a is not result_b
    # switching back to path_a after visiting path_b must reparse, since
    # the cache only remembers one (path, mtime) pair at a time.
    assert result_a_again.has_transactions
