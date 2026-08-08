"""mtime-gated cache for the configured workbook.

Per `data/finances-tech-research/report.md` section 4: "Use an mtime
check on the canonical workbook, gated behind a small cache, so a
dashboard request only re-parses when the file has actually changed
since the last read." No `watchdog`/file-watching dependency needed at
this data volume - every request just checks `os.path.getmtime()`
(a cheap stat syscall) and only re-parses (and re-categorizes) when the
file's mtime has actually moved since the last read.
"""

from __future__ import annotations

import os
import threading

from .excel_parser import ParseResult, parse_workbook


class WorkbookCache:
    """Caches the most recently parsed `ParseResult` for one path at a
    time, keyed on (path, mtime). Safe to share across requests within a
    single process - a `Lock` guards the read-check-parse-store sequence
    so two near-simultaneous requests can't both pay for a redundant
    reparse (and, more importantly, so neither ever observes a
    half-updated cache).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path: str | None = None
        self._mtime: float | None = None
        self._result: ParseResult | None = None

    def get(self, path: str) -> ParseResult:
        """Return the parsed transactions/errors for `path`, re-parsing
        only if `path` differs from the last call or the file's mtime has
        changed since then. Propagates `OSError` (e.g. file moved/deleted
        since it was configured) and `ExcelParseError` (unreadable/
        malformed file) to the caller - callers already handle
        `ExcelParseError` for the "no file configured yet" case, and an
        `OSError` here maps to the same "fall back to setup" story.
        """
        mtime = os.path.getmtime(path)  # raises OSError if missing
        with self._lock:
            if self._result is None or self._path != path or self._mtime != mtime:
                self._result = parse_workbook(path)
                self._path = path
                self._mtime = mtime
            return self._result

    def invalidate(self) -> None:
        """Force the next `get()` to re-parse regardless of mtime -
        useful right after the configured path itself changes.
        """
        with self._lock:
            self._path = None
            self._mtime = None
            self._result = None


# Module-level singleton: one configured file is read at a time per
# running app instance (single-user, single-window desktop app).
_cache = WorkbookCache()


def get_parsed(path: str) -> ParseResult:
    return _cache.get(path)


def invalidate() -> None:
    _cache.invalidate()
