from app import create_app
from app.config import save_config
from scripts.generate_sample_data import build_workbook


def _client():
    app = create_app()
    app.testing = True
    return app.test_client()


def _configure_sample_file(tmp_path, seed=7, weeks=6):
    path = tmp_path / "spending.xlsx"
    build_workbook(seed=seed, weeks=weeks).save(path)
    save_config(numbers_path=str(path))
    return path


def test_index_shows_setup_screen_when_not_configured():
    client = _client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Let" in resp.data and b"set up" in resp.data
    assert b"Choose file" in resp.data


def test_index_shows_dashboard_shell_once_configured(tmp_path):
    _configure_sample_file(tmp_path)
    client = _client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Dashboard" in resp.data
    assert b"Ledger" in resp.data


def test_setup_route_always_renders_setup_even_when_configured(tmp_path):
    _configure_sample_file(tmp_path)
    client = _client()
    resp = client.get("/setup")
    assert resp.status_code == 200
    assert b"Choose file" in resp.data


def test_get_config_reports_unconfigured_state_by_default():
    client = _client()
    resp = client.get("/api/config")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["configured"] is False
    assert body["numbers_path"] is None


def test_post_config_rejects_missing_file():
    client = _client()
    resp = client.post("/api/config", json={"numbers_path": "/does/not/exist.numbers"})
    assert resp.status_code == 400
    assert "not be found" in resp.get_json()["error"]


def test_post_config_rejects_unsupported_extension(tmp_path):
    bad = tmp_path / "notes.txt"
    bad.write_text("hi")
    client = _client()
    resp = client.post("/api/config", json={"numbers_path": str(bad)})
    assert resp.status_code == 400
    error = resp.get_json()["error"].lower()
    assert "xlsx" in error and "numbers" in error


def test_post_config_accepts_a_real_file_and_persists_it(tmp_path):
    path = tmp_path / "spending.xlsx"
    build_workbook(seed=1, weeks=1).save(path)

    client = _client()
    resp = client.post("/api/config", json={"numbers_path": str(path), "display_name": "Alex"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["configured"] is True
    assert body["numbers_path"] == str(path)
    assert body["display_name"] == "Alex"

    # a follow-up GET / now renders the dashboard shell, not setup
    resp2 = client.get("/")
    assert b"Dashboard" in resp2.data


def test_post_config_can_update_view_state_only():
    client = _client()
    resp = client.post("/api/config", json={"last_tab": "ledger", "last_period_type": "month"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["last_tab"] == "ledger"
    assert body["last_period_type"] == "month"


def test_post_config_ignores_invalid_period_type():
    client = _client()
    client.post("/api/config", json={"last_period_type": "fortnight"})
    resp = client.get("/api/config")
    assert resp.get_json()["last_period_type"] == "week"  # unchanged default


def test_dashboard_requires_configuration():
    client = _client()
    resp = client.get("/api/dashboard")
    assert resp.status_code == 400
    assert resp.get_json()["configured"] is False


def test_dashboard_returns_full_summary_once_configured(tmp_path):
    _configure_sample_file(tmp_path)
    client = _client()
    resp = client.get("/api/dashboard?period=month")
    assert resp.status_code == 200
    body = resp.get_json()
    for field in (
        "total",
        "count",
        "by_merchant",
        "by_card",
        "by_category",
        "delta",
        "prev_period",
        "next_period",
        "recent_transactions",
        "uncategorized_count",
    ):
        assert field in body


def test_dashboard_rejects_invalid_period(tmp_path):
    _configure_sample_file(tmp_path)
    client = _client()
    resp = client.get("/api/dashboard?period=fortnight")
    assert resp.status_code == 400


def test_dashboard_accepts_an_explicit_date(tmp_path):
    _configure_sample_file(tmp_path)
    client = _client()
    resp = client.get("/api/dashboard?period=week&date=2024-01-15")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["start"] <= "2024-01-15" <= body["end"]


def test_transactions_requires_configuration():
    client = _client()
    resp = client.get("/api/transactions")
    assert resp.status_code == 400


def test_transactions_returns_paginated_results(tmp_path):
    _configure_sample_file(tmp_path, weeks=10)
    client = _client()
    resp = client.get("/api/transactions?limit=5&offset=0")
    assert resp.status_code == 200
    body = resp.get_json()
    assert len(body["transactions"]) <= 5
    assert body["total"] >= len(body["transactions"])
    assert "categories" in body


def test_transactions_search_filters_by_merchant_substring(tmp_path):
    _configure_sample_file(tmp_path, weeks=10)
    client = _client()
    resp = client.get("/api/transactions?search=starbucks")
    body = resp.get_json()
    for t in body["transactions"]:
        assert "starbucks" in t["merchant"].lower()


def test_transactions_category_filter(tmp_path):
    _configure_sample_file(tmp_path, weeks=10)
    client = _client()
    resp = client.get("/api/transactions?category=Dining Out")
    body = resp.get_json()
    for t in body["transactions"]:
        assert t["category"] == "Dining Out"


def test_transactions_sorted_by_date_descending(tmp_path):
    _configure_sample_file(tmp_path, weeks=10)
    client = _client()
    resp = client.get("/api/transactions?limit=2000")
    body = resp.get_json()
    dates = [t["date"] for t in body["transactions"]]
    assert dates == sorted(dates, reverse=True)


def test_no_person_filter_or_shared_view_exists_anywhere_in_the_api(tmp_path):
    """No combined/household view, no per-transaction
    "who made this" field, no personFilter-shaped concept anywhere.
    """
    _configure_sample_file(tmp_path, weeks=3)
    client = _client()

    dashboard = client.get("/api/dashboard").get_json()
    txns = client.get("/api/transactions").get_json()

    for blob in (dashboard, txns):
        serialized = str(blob).lower()
        assert "person" not in serialized
        assert "both" not in serialized

    for txn in txns["transactions"]:
        assert set(txn.keys()) == {"date", "card", "merchant", "amount", "category", "subcategory", "row"}


def test_a_pasted_path_may_be_wrapped_in_quotes(tmp_path):
    path = tmp_path / "spending.xlsx"
    build_workbook(weeks=1).save(path)
    resp = _client().post("/api/config", json={"numbers_path": f'"{path}"'})
    assert resp.status_code == 200
    assert resp.get_json()["numbers_path"] == str(path)
