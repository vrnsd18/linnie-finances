"""HTTP routes for Linnie Finances.

Replaces the `fm/finances-webapp-1` prototype's stateless "upload a file,
get one JSON response back" model with a persistent, configured-file
model: `/` renders the first-launch setup screen until a valid
`.numbers`/`.xlsx` path is configured (hard requirement 2), after which it
renders the Dashboard/Ledger shell; `/api/dashboard` and
`/api/transactions` read the configured file on every request through
`app/cache.py`'s mtime-gated cache, so they're cheap to poll but always
reflect the latest data on disk.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from .aggregate import PERIOD_TYPES, get_dashboard
from .cache import get_parsed, invalidate as invalidate_cache
from .categorize import ALL_CATEGORIES
from .config import is_configured, load_config, save_config
from .excel_parser import SUPPORTED_EXTENSIONS, ExcelParseError


def _parse_date_arg(value):
    if not value:
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        return None


def _load_transactions(numbers_path: str):
    """Read the configured file through the cache, translating the two
    ways it can fail (parse error, or the file having gone missing/
    unreadable since it was configured) into one clear message rather
    than a raw exception.
    """
    try:
        return get_parsed(numbers_path), None
    except ExcelParseError as exc:
        return None, str(exc)
    except OSError as exc:
        return None, f"Could not read the configured file: {exc}"


def register(app: Flask) -> None:
    @app.get("/")
    def index():
        config = load_config()
        if not is_configured(config):
            return render_template(
                "setup.html",
                display_name=config.get("display_name") or "",
                configured_path=config.get("numbers_path") or "",
            )
        return render_template(
            "dashboard.html",
            display_name=config.get("display_name") or "",
            last_tab=config.get("last_tab") or "dashboard",
            last_period_type=config.get("last_period_type") or "week",
        )

    @app.get("/setup")
    def setup_page():
        # Always renders the setup screen (unlike `/`, which only shows it
        # before a valid path is configured) - reachable from the app's
        # own "Change file" control so a user can re-point the app at a
        # different .numbers file later without editing config.json by hand.
        config = load_config()
        return render_template(
            "setup.html",
            display_name=config.get("display_name") or "",
            configured_path=config.get("numbers_path") or "",
            allow_cancel=is_configured(config),
        )

    @app.get("/api/config")
    def get_config():
        config = load_config()
        config["configured"] = is_configured(config)
        return jsonify(config)

    @app.post("/api/config")
    def set_config():
        data = request.get_json(force=True, silent=True) or {}
        updates = {}

        if "numbers_path" in data:
            raw_path = (data.get("numbers_path") or "").strip()
            if not raw_path:
                return jsonify(error="No file was selected."), 400
            path = Path(raw_path)
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                return (
                    jsonify(error=f"Please choose a {' or '.join(SUPPORTED_EXTENSIONS)} file."),
                    400,
                )
            if not path.is_file():
                return jsonify(error="That file could not be found."), 400
            updates["numbers_path"] = str(path)

        if "display_name" in data:
            name = (data.get("display_name") or "").strip()
            updates["display_name"] = name or None

        if "last_tab" in data:
            updates["last_tab"] = data.get("last_tab")

        if "last_period_type" in data:
            period_type = data.get("last_period_type")
            if period_type in PERIOD_TYPES:
                updates["last_period_type"] = period_type

        config = save_config(**updates)
        if "numbers_path" in updates:
            invalidate_cache()
        config["configured"] = is_configured(config)
        return jsonify(config)

    @app.get("/api/dashboard")
    def dashboard():
        config = load_config()
        if not is_configured(config):
            return jsonify(error="No .numbers file configured yet.", configured=False), 400

        period_type = request.args.get("period", "week")
        if period_type not in PERIOD_TYPES:
            return jsonify(error=f"Invalid period. Use one of: {', '.join(PERIOD_TYPES)}."), 400

        reference_date = _parse_date_arg(request.args.get("date")) or dt.date.today()

        result, error = _load_transactions(config["numbers_path"])
        if error:
            return jsonify(error=error, configured=True), 400

        summary = get_dashboard(result.transactions, period_type, reference_date)
        summary["configured"] = True
        summary["transaction_count_total"] = len(result.transactions)
        summary["row_errors"] = [{"row": e.row, "message": e.message} for e in result.errors]
        return jsonify(summary)

    @app.get("/api/transactions")
    def transactions():
        config = load_config()
        if not is_configured(config):
            return jsonify(error="No .numbers file configured yet.", configured=False), 400

        result, error = _load_transactions(config["numbers_path"])
        if error:
            return jsonify(error=error, configured=True), 400

        search = (request.args.get("search") or "").strip().lower()
        category = (request.args.get("category") or "").strip()
        try:
            limit = min(max(int(request.args.get("limit", 200)), 1), 2000)
        except ValueError:
            limit = 200
        try:
            offset = max(int(request.args.get("offset", 0)), 0)
        except ValueError:
            offset = 0

        all_txns = result.transactions
        categories_present = sorted({t.category for t in all_txns})

        filtered = all_txns
        if search:
            filtered = [t for t in filtered if search in t.merchant.lower()]
        if category:
            filtered = [t for t in filtered if t.category == category]

        filtered = sorted(filtered, key=lambda t: (t.date, t.row), reverse=True)
        total = len(filtered)
        page = filtered[offset : offset + limit]

        return jsonify(
            configured=True,
            transactions=[t.to_dict() for t in page],
            total=total,
            limit=limit,
            offset=offset,
            categories=categories_present or ALL_CATEGORIES,
        )
